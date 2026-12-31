"""PyCBC/LALSuite waveform generation and band-limited Fourier conversion."""
from __future__ import annotations

import math
import os
import time
import warnings as pywarnings
from dataclasses import replace
from pathlib import Path
from typing import Any

import numpy as np

from .catalog import TEMPLATES_BY_NAME, WaveformTemplate
from .models import (
    BinaryParameters,
    WaveformGenerationError,
    WaveformGrid,
    WaveformRequest,
    WaveformResult,
    WaveformSamplingError,
    WaveformUnavailableError,
    WaveformValidationError,
)
from .physics import f_isco_hz

_ZERO_SPIN_TOL = 1.0e-15
_SPIN_MAGNITUDE_TOL = 1.0e-12


def _finite(value: Any) -> bool:
    try:
        return math.isfinite(float(value))
    except (TypeError, ValueError):
        return False


def validate_request(request: WaveformRequest) -> WaveformTemplate:
    """Validate a request and return the corresponding template.

    The checks are intentionally explicit: unsupported spin components and
    invalid physical ranges must fail before PyCBC is called, with a message
    that can be shown in the UI.
    """
    template = TEMPLATES_BY_NAME.get(request.template)
    if template is None:
        raise WaveformValidationError(
            f"unknown waveform template {request.template!r}; "
            f"available: {', '.join(TEMPLATES_BY_NAME)}"
        )
    params = request.parameters
    if params.mass1_msun <= 0.0 or params.mass2_msun <= 0.0:
        raise WaveformValidationError("both component masses must be positive")
    if params.distance_mpc <= 0.0:
        raise WaveformValidationError("distance_mpc must be positive")
    if not _finite(params.inclination_rad):
        raise WaveformValidationError("inclination_rad must be finite")
    if not 0.0 <= float(params.inclination_rad) <= math.pi:
        raise WaveformValidationError("inclination_rad must lie in [0, pi]")
    if not _finite(params.coa_phase_rad):
        raise WaveformValidationError("coa_phase_rad must be finite")
    for label in ("mass1_msun", "mass2_msun", "distance_mpc"):
        if not _finite(getattr(params, label)):
            raise WaveformValidationError(f"{label} must be finite")
    if isinstance(request.max_nyquist_factor, bool) or not isinstance(request.max_nyquist_factor, int):
        raise WaveformValidationError("max_nyquist_factor must be one of the integers 2, 4, 8, ...")
    if request.max_nyquist_factor < request.grid.nyquist_factor:
        raise WaveformValidationError(
            "max_nyquist_factor must be at least the grid's nyquist_factor"
        )

    spins = (
        params.spin1x,
        params.spin1y,
        params.spin1z,
        params.spin2x,
        params.spin2y,
        params.spin2z,
    )
    if not all(_finite(value) for value in spins):
        raise WaveformValidationError("all spin components must be finite")

    if template.spin_mode == "none":
        if any(abs(value) > _ZERO_SPIN_TOL for value in spins):
            raise WaveformValidationError(
                f"{template.name} is a non-spinning LAL approximant; "
                "all spin components must be exactly zero"
            )
    elif template.spin_mode == "aligned":
        for parts in ((params.spin1x, params.spin1y), (params.spin2x, params.spin2y)):
            if any(abs(value) > _ZERO_SPIN_TOL for value in parts):
                raise WaveformValidationError(
                    f"{template.name} supports aligned spins only; "
                    "spin x/y components must be zero"
                )
        if abs(params.spin1z) > 1.0 + _SPIN_MAGNITUDE_TOL or abs(params.spin2z) > 1.0 + _SPIN_MAGNITUDE_TOL:
            raise WaveformValidationError("aligned spin magnitudes must satisfy |chi| <= 1")
    elif template.spin_mode == "full":
        norm1 = math.sqrt(params.spin1x**2 + params.spin1y**2 + params.spin1z**2)
        norm2 = math.sqrt(params.spin2x**2 + params.spin2y**2 + params.spin2z**2)
        if norm1 > 1.0 + _SPIN_MAGNITUDE_TOL or norm2 > 1.0 + _SPIN_MAGNITUDE_TOL:
            raise WaveformValidationError("spin magnitudes must satisfy |chi| <= 1")
    else:
        raise WaveformValidationError(f"unknown spin mode for {template.name}: {template.spin_mode!r}")

    return template


def _ensure_project_lal_data_path() -> None:
    """Prefer the project-local official LAL data directory when it exists."""
    data_dir = Path(__file__).resolve().parents[2] / "data" / "lal"
    if not data_dir.is_dir():
        return
    current = [entry for entry in os.environ.get("LAL_DATA_PATH", "").split(os.pathsep) if entry]
    if str(data_dir) not in current:
        current.insert(0, str(data_dir))
    os.environ["LAL_DATA_PATH"] = os.pathsep.join(current)


def _load_pycbc():
    _ensure_project_lal_data_path()
    try:
        import pycbc
        from pycbc.types import FrequencySeries
        from pycbc.waveform import get_fd_waveform, get_td_waveform
    except Exception as exc:  # pragma: no cover - exercised in environments without PyCBC
        raise WaveformUnavailableError(
            "PyCBC/LALSuite is not available in this Python environment. "
            "Use the project runtime environment or the Docker entry point."
        ) from exc
    return get_fd_waveform, get_td_waveform, FrequencySeries, getattr(pycbc, "__version__", "unknown")


def _call_kwargs(
    template: WaveformTemplate,
    params: BinaryParameters,
    grid: WaveformGrid,
) -> dict[str, float]:
    kwargs: dict[str, float] = {
        "mass1": float(params.mass1_msun),
        "mass2": float(params.mass2_msun),
        "distance": float(params.distance_mpc),
        "inclination": float(params.inclination_rad),
        "coa_phase": float(params.coa_phase_rad),
        "f_lower": float(grid.f_lower_hz),
        "f_final": float(grid.f_final_hz),
    }
    if template.spin_mode in ("aligned", "full"):
        kwargs["spin1z"] = float(params.spin1z)
        kwargs["spin2z"] = float(params.spin2z)
    if template.spin_mode == "full":
        kwargs["spin1x"] = float(params.spin1x)
        kwargs["spin1y"] = float(params.spin1y)
        kwargs["spin2x"] = float(params.spin2x)
        kwargs["spin2y"] = float(params.spin2y)
    if template.uses_fd:
        kwargs["delta_f"] = float(grid.delta_f_hz)
    else:
        kwargs["delta_t"] = float(grid.delta_t_s)
    return kwargs


def _dedupe_warnings(items: list[str]) -> tuple[str, ...]:
    seen: set[str] = set()
    result: list[str] = []
    for item in items:
        text = item.strip()
        if text and text not in seen:
            seen.add(text)
            result.append(text[:500])
    return tuple(result)


def _call_pycbc(
    request: WaveformRequest,
    template: WaveformTemplate,
    start_grid: WaveformGrid,
    allow_adaptive: bool,
) -> tuple[Any, Any, WaveformGrid, float, list[dict[str, Any]], list[str]]:
    get_fd_waveform, get_td_waveform, _frequency_series_cls, pycbc_version = _load_pycbc()
    func = get_fd_waveform if template.uses_fd else get_td_waveform
    grid = start_grid
    retries: list[dict[str, Any]] = []
    warning_messages: list[str] = []
    last_exception: BaseException | None = None
    while True:
        kwargs = _call_kwargs(template, request.parameters, grid)
        try:
            with pywarnings.catch_warnings(record=True) as caught:
                pywarnings.simplefilter("default")
                started = time.perf_counter()
                hp, hc = func(approximant=template.name, **kwargs)
                call_seconds = time.perf_counter() - started
            warning_messages.extend(str(item.message) for item in caught)
            return hp, hc, grid, call_seconds, retries, warning_messages
        except (RuntimeError, ValueError) as exc:
            last_exception = exc
            message = str(exc)
            # LAL's time-domain EOB branch refuses a sampling rate whose Nyquist
            # frequency is below the ringdown frequency.  Increasing the
            # oversampling factor resolves this without changing the requested
            # analysis band [f_lower, f_final].
            can_retry = (
                not template.uses_fd
                and template.name == "SEOBNRv4"
                and allow_adaptive
                and grid.nyquist_factor * 2 <= request.max_nyquist_factor
                and (
                    "input domain error" in message.lower()
                    or "nyquist" in message.lower()
                    or "internal function call failed" in message.lower()
                )
            )
            if can_retry:
                next_factor = grid.nyquist_factor * 2
                retries.append(
                    {
                        "from_nyquist_factor": int(grid.nyquist_factor),
                        "to_nyquist_factor": int(next_factor),
                        "failure": message[:500],
                    }
                )
                warning_messages.append(
                    "SEOBNRv4 reported an input-domain/Nyquist error at nyquist_factor="
                    f"{grid.nyquist_factor}; retried with nyquist_factor={next_factor}."
                )
                grid = replace(grid, nyquist_factor=next_factor)
                continue
            hint = ""
            if template.lal_data_file is not None:
                hint = (
                    f" The template requires the official LALSuite waveform data file "
                    f"{template.lal_data_file}; the current LAL_DATA_PATH may not contain it."
                )
            if template.name == "SEOBNRv4":
                hint = (
                    " SEOBNRv4 requires the sampling Nyquist frequency to exceed its ringdown "
                    "frequency. Increase nyquist_factor (the retry limit was "
                    f"{request.max_nyquist_factor}) or adjust the requested band."
                )
            raise WaveformGenerationError(
                f"PyCBC/LALSuite failed to generate {template.name}: {message}.{hint}"
            ) from exc
    # Unreachable, but keeps static analyzers satisfied.
    raise WaveformGenerationError(
        f"PyCBC/LALSuite failed to generate {template.name}: {last_exception}"
    ) from last_exception


def _ensure_band_limited(
    hp_fd: np.ndarray,
    hc_fd: np.ndarray,
    grid: WaveformGrid,
) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    mask = grid.active_mask()
    hp = np.asarray(hp_fd, dtype=np.complex128).copy()
    hc = np.asarray(hc_fd, dtype=np.complex128).copy()
    hp[~mask] = 0.0
    hc[~mask] = 0.0
    return hp, hc, mask


def _project_bandlimited_spectrum(
    raw_hp: Any,
    raw_hc: Any,
    grid: WaveformGrid,
) -> tuple[np.ndarray, np.ndarray, np.ndarray, dict[str, Any]]:
    raw_hp_array = np.asarray(raw_hp.numpy(), dtype=np.complex128)
    raw_hc_array = np.asarray(raw_hc.numpy(), dtype=np.complex128)
    hp = np.zeros(grid.n_freq_full, dtype=np.complex128)
    hc = np.zeros(grid.n_freq_full, dtype=np.complex128)
    # Only frequencies at or below f_final are retained.  The raw FD output can
    # be longer than n_band for some IMR approximants; those extra bins are
    # outside the requested analysis band and are intentionally discarded.
    n_copy = min(grid.n_band + 1, raw_hp_array.size, raw_hc_array.size)
    hp[:n_copy] = raw_hp_array[:n_copy]
    hc[:n_copy] = raw_hc_array[:n_copy]
    hp, hc, mask = _ensure_band_limited(hp, hc, grid)
    metadata = {
        "raw_fd_length": int(raw_hp_array.size),
        "raw_fd_fmax_hz": float(raw_hp.sample_frequencies[-1]),
        "raw_fd_epoch_s": float(raw_hp.epoch),
        "raw_bandwidth_trimmed": bool(raw_hp_array.size > grid.n_band + 1),
        "copied_frequency_bins": int(n_copy),
    }
    return hp, hc, mask, metadata


def _time_from_spectrum(
    spectrum: np.ndarray,
    grid: WaveformGrid,
    epoch_s: float,
    FrequencySeries: Any,
) -> np.ndarray:
    try:
        series = FrequencySeries(
            np.asarray(spectrum, dtype=np.complex128),
            delta_f=grid.delta_f_hz,
            epoch=float(epoch_s),
        )
        time_series = series.to_timeseries(delta_t=grid.delta_t_s)
    except Exception as exc:
        raise WaveformGenerationError(
            f"PyCBC inverse transform failed: {type(exc).__name__}: {exc}"
        ) from exc
    array = np.asarray(time_series.numpy(), dtype=float)
    if array.shape != (grid.n_time,):
        raise WaveformGenerationError(
            f"PyCBC inverse transform returned {array.size} samples; expected {grid.n_time}"
        )
    if not np.all(np.isfinite(array)):
        raise WaveformGenerationError("PyCBC inverse transform returned non-finite samples")
    return array


def _process_fd_native(
    raw_hp: Any,
    raw_hc: Any,
    grid: WaveformGrid,
    FrequencySeries: Any,
) -> tuple[np.ndarray, np.ndarray, np.ndarray, np.ndarray, np.ndarray, np.ndarray, np.ndarray, dict[str, Any]]:
    if not math.isclose(float(raw_hp.delta_f), grid.delta_f_hz, rel_tol=1e-12, abs_tol=0.0):
        raise WaveformGenerationError(
            f"PyCBC returned delta_f={raw_hp.delta_f} but grid requested {grid.delta_f_hz}"
        )
    hp_fd, hc_fd, mask, raw_meta = _project_bandlimited_spectrum(raw_hp, raw_hc, grid)
    times_hp = _time_from_spectrum(hp_fd, grid, float(raw_hp.epoch), FrequencySeries)
    times_hc = _time_from_spectrum(hc_fd, grid, float(raw_hc.epoch), FrequencySeries)
    # Both polarizations share the same native time grid.  Keep one common axis
    # based on hp, but fail loudly if PyCBC ever breaks that assumption.
    if times_hp.shape != times_hc.shape:
        raise WaveformGenerationError("hp and hc inverse transforms returned different lengths")
    epoch_seconds = float(raw_hp.epoch)
    if not math.isclose(float(raw_hc.epoch), epoch_seconds, rel_tol=0.0, abs_tol=1e-9):
        raise WaveformGenerationError("hp and hc use different time epochs")
    times_s = epoch_seconds + np.arange(grid.n_time, dtype=float) * grid.delta_t_s
    info = {
        **raw_meta,
        "conversion": "native frequency-domain -> band-limit -> PyCBC inverse FFT",
        "time_epoch_s": epoch_seconds,
        "time_window": "none",
    }
    return (
        hp_fd,
        hc_fd,
        times_s,
        times_hp,
        times_hc,
        grid.frequencies_hz(),
        mask,
        info,
    )


def _process_td_native(
    raw_hp: Any,
    raw_hc: Any,
    grid: WaveformGrid,
) -> tuple[np.ndarray, np.ndarray, np.ndarray, np.ndarray, np.ndarray, np.ndarray, np.ndarray, dict[str, Any]]:
    if not math.isclose(float(raw_hp.delta_t), grid.delta_t_s, rel_tol=1e-10, abs_tol=0.0):
        raise WaveformGenerationError(
            f"PyCBC returned delta_t={raw_hp.delta_t} but grid requested {grid.delta_t_s}"
        )
    native_hp = np.asarray(raw_hp.numpy(), dtype=float)
    native_hc = np.asarray(raw_hc.numpy(), dtype=float)
    if native_hp.size > grid.n_time:
        raise WaveformSamplingError(
            "The native time-domain waveform is longer than the requested segment: "
            f"{native_hp.size} samples > {grid.n_time} samples. "
            "Reduce delta_f (increasing the segment duration 1/delta_f) to fit the waveform."
        )
    try:
        fs_hp = raw_hp.to_frequencyseries(delta_f=grid.delta_f_hz)
        fs_hc = raw_hc.to_frequencyseries(delta_f=grid.delta_f_hz)
    except Exception as exc:
        raise WaveformSamplingError(
            f"PyCBC time-to-frequency conversion failed: {type(exc).__name__}: {exc}"
        ) from exc
    hp_fd = np.asarray(fs_hp.numpy(), dtype=np.complex128)
    hc_fd = np.asarray(fs_hc.numpy(), dtype=np.complex128)
    if hp_fd.shape != (grid.n_freq_full,):
        raise WaveformGenerationError(
            f"PyCBC FFT returned {hp_fd.size} frequency bins; expected {grid.n_freq_full}"
        )
    hp_fd, hc_fd, mask = _ensure_band_limited(hp_fd, hc_fd, grid)

    hp_td = np.zeros(grid.n_time, dtype=float)
    hc_td = np.zeros(grid.n_time, dtype=float)
    hp_td[: native_hp.size] = native_hp
    hc_td[: native_hc.size] = native_hc
    epoch_seconds = float(raw_hp.start_time)
    if not math.isclose(float(raw_hc.start_time), epoch_seconds, rel_tol=0.0, abs_tol=1e-9):
        raise WaveformGenerationError("hp and hc time series use different start times")
    times_s = epoch_seconds + np.arange(grid.n_time, dtype=float) * grid.delta_t_s
    info = {
        "conversion": "native time-domain -> zero-pad -> PyCBC FFT -> band-limit",
        "time_epoch_s": epoch_seconds,
        "time_window": "none",
        "native_td_samples": int(native_hp.size),
        "native_td_duration_s": float(native_hp.size * raw_hp.delta_t),
        "native_td_peak_time_s": float(
            epoch_seconds + int(np.argmax(np.abs(native_hp))) * grid.delta_t_s
        ),
    }
    return (
        hp_fd,
        hc_fd,
        times_s,
        hp_td,
        hc_td,
        grid.frequencies_hz(),
        mask,
        info,
    )


def _isco_warning(template: WaveformTemplate, params: BinaryParameters, grid: WaveformGrid) -> str | None:
    if template.category != "PN" or params.total_mass_msun <= 0.0:
        return None
    f_isco = f_isco_hz(params.total_mass_msun)
    if grid.f_final_hz > 1.01 * f_isco:
        return (
            f"f_final={grid.f_final_hz:.6g} Hz exceeds the nonspinning ISCO estimate "
            f"f_ISCO≈{f_isco:.6g} Hz for total mass {params.total_mass_msun:.6g} M_sun; "
            f"{template.name} is an inspiral-only PN model, so the requested extension must not "
            "be interpreted as a complete IMR waveform."
        )
    return None


def generate_waveform(request: WaveformRequest) -> WaveformResult:
    """Generate a waveform using PyCBC and return a canonical result object."""
    template = validate_request(request)
    import_started = time.perf_counter()
    _load_pycbc()
    pycbc_import_seconds = time.perf_counter() - import_started
    started = time.perf_counter()
    pycbc_hp, pycbc_hc, actual_grid, raw_seconds, retries, warning_messages = _call_pycbc(
        request,
        template,
        request.grid,
        allow_adaptive=request.allow_adaptive_sampling,
    )
    conversion_started = time.perf_counter()
    _get_fd, _get_td, frequency_series_cls, pycbc_version = _load_pycbc()

    if template.uses_fd:
        converted = _process_fd_native(pycbc_hp, pycbc_hc, actual_grid, frequency_series_cls)
    else:
        converted = _process_td_native(pycbc_hp, pycbc_hc, actual_grid)
    conversion_seconds = time.perf_counter() - conversion_started
    hp_fd, hc_fd, times_s, hp_td, hc_td, frequencies_hz, mask, conversion_info = converted

    warnings_out: list[str] = list(warning_messages)
    isco_warning = _isco_warning(template, request.parameters, actual_grid)
    if isco_warning:
        warnings_out.append(isco_warning)
    if actual_grid.nyquist_factor != request.grid.nyquist_factor:
        warnings_out.append(
            "Adaptive sampling increased nyquist_factor from "
            f"{request.grid.nyquist_factor} to {actual_grid.nyquist_factor} for {template.name}; "
            "the active frequency band is unchanged, but the time grid is finer."
        )
    warnings_clean = _dedupe_warnings(warnings_out)

    for label, array in (("hp_fd", hp_fd), ("hc_fd", hc_fd), ("hp_td", hp_td), ("hc_td", hc_td)):
        if not np.all(np.isfinite(array)):
            raise WaveformGenerationError(f"{label} contains non-finite values")
    if not np.any(np.abs(hp_fd[mask]) > 0.0):
        raise WaveformGenerationError("the generated frequency-domain waveform is identically zero in the active band")

    metadata: dict[str, Any] = {
        "approximant": template.name,
        "category": template.category,
        "native_domain": "fd" if template.uses_fd else "td",
        "native_domain_label": template.domain,
        "spin_mode": template.spin_mode,
        "pycbc_version": pycbc_version,
        "requested_grid": request.grid.as_dict(),
        "effective_grid": actual_grid.as_dict(),
        "adaptive_sampling": {
            "enabled": bool(request.allow_adaptive_sampling),
            "requested_nyquist_factor": int(request.grid.nyquist_factor),
            "effective_nyquist_factor": int(actual_grid.nyquist_factor),
            "max_nyquist_factor": int(request.max_nyquist_factor),
            "retries": retries,
        },
        "pycbc_seconds": float(raw_seconds),
        "conversion_seconds": float(conversion_seconds),
        "pycbc_import_seconds": float(pycbc_import_seconds),
        "generation_seconds": float(time.perf_counter() - started),
        "time_origin_note": (
            "Stored time coordinates retain the native PyCBC/LAL convention; for a frequency-domain "
            "IMR waveform the coalescence/ringdown wraps around the FFT cycle boundary. The "
            "Streamlit/API display view rolls the periodic series so merger is at t=0; stored "
            "arrays and their frequency content are unchanged. No inter-template peak alignment."
        ),
        "display_time_centering": (
            "UI/API time plots use a cyclic display roll to center merger at t=0; "
            "stored times_s/hp_td remain native."
        ),
        **conversion_info,
    }

    return WaveformResult(
        template=template.name,
        category=template.category,
        native_domain="fd" if template.uses_fd else "td",
        parameters=request.parameters,
        requested_grid=request.grid,
        grid=actual_grid,
        frequencies_hz=frequencies_hz,
        hp_fd=hp_fd,
        hc_fd=hc_fd,
        times_s=times_s,
        hp_td=hp_td,
        hc_td=hc_td,
        band_mask=mask,
        metadata=metadata,
        generation_seconds=float(time.perf_counter() - started),
        warnings=warnings_clean,
    )


__all__ = ["generate_waveform", "validate_request"]
