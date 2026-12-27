"""Generate several waveform templates under one common request.

The comparison is deliberately diagnostic: it records failures/skips rather
than forcing incompatible templates into one table.  Phase alignment removes
an overall phase and a linear group-delay slope at a common reference
frequency; it is a display/comparison convention, not a change to the stored
physical waveform.
"""
from __future__ import annotations

import time
from dataclasses import dataclass, replace
from typing import Mapping, Sequence

import numpy as np

from .generator import generate_waveform
from .models import (
    WaveformError,
    WaveformRequest,
    WaveformResult,
    WaveformValidationError,
)


@dataclass(frozen=True)
class ComparisonItem:
    template: str
    status: str
    result: WaveformResult | None = None
    error: str | None = None

    @property
    def ok(self) -> bool:
        return self.status == "ok" and self.result is not None


@dataclass(frozen=True)
class ComparisonResult:
    base_request: WaveformRequest
    items: tuple[ComparisonItem, ...]
    elapsed_seconds: float

    @property
    def successful_items(self) -> tuple[ComparisonItem, ...]:
        return tuple(item for item in self.items if item.ok)

    @property
    def unsuccessful_items(self) -> tuple[ComparisonItem, ...]:
        return tuple(item for item in self.items if not item.ok)


@dataclass(frozen=True)
class PhaseAlignment:
    frequencies_hz: np.ndarray
    phase_rad: np.ndarray
    reference_frequency_hz: float
    phase_at_reference_rad: float
    phase_slope_rad_per_hz: float


def compare_templates(
    base_request: WaveformRequest,
    template_names: Sequence[str],
    *,
    precomputed: Mapping[str, WaveformResult] | None = None,
) -> ComparisonResult:
    """Generate a list of templates with the same parameters and grid.

    Templates that reject the requested spin configuration are recorded as
    ``skipped``.  Generation/data errors are recorded as ``failed``.  A template
    can never silently fall back to another model.
    """
    names: list[str] = []
    for name in template_names:
        if name not in names:
            names.append(name)
    if not names:
        raise ValueError("at least one template is required for comparison")

    precomputed = precomputed or {}
    started = time.perf_counter()
    items: list[ComparisonItem] = []
    for name in names:
        existing = precomputed.get(name)
        if existing is not None:
            items.append(ComparisonItem(template=name, status="ok", result=existing))
            continue
        request = replace(base_request, template=name)
        try:
            result = generate_waveform(request)
        except WaveformValidationError as exc:
            items.append(ComparisonItem(template=name, status="skipped", error=str(exc)))
        except WaveformError as exc:
            items.append(ComparisonItem(template=name, status="failed", error=str(exc)))
        except Exception as exc:  # keep one bad model from hiding all others
            items.append(
                ComparisonItem(
                    template=name,
                    status="failed",
                    error=f"{type(exc).__name__}: {exc}",
                )
            )
        else:
            items.append(ComparisonItem(template=name, status="ok", result=result))
    return ComparisonResult(
        base_request=base_request,
        items=tuple(items),
        elapsed_seconds=time.perf_counter() - started,
    )


def common_active_frequencies(results: Sequence[WaveformResult]) -> np.ndarray:
    """Return the shared active frequency grid or fail if it is not shared."""
    if not results:
        raise ValueError("no waveform results")
    freqs = results[0].active_band()[0]
    for result in results[1:]:
        other = result.active_band()[0]
        if other.shape != freqs.shape or not np.allclose(freqs, other, rtol=1e-12, atol=0.0):
            raise ValueError("comparison results do not share a common active frequency grid")
    return freqs


def phase_alignment(
    frequencies_hz: np.ndarray,
    strain_fd: np.ndarray,
    *,
    reference_frequency_hz: float | None = None,
) -> PhaseAlignment:
    """Remove constant phase and local group-delay slope at a reference bin.

    This is a transparent template-comparison alignment.  It does not alter the
    waveform result; callers use it only for display and diagnostic metrics.
    """
    freqs = np.asarray(frequencies_hz, dtype=float)
    strain = np.asarray(strain_fd, dtype=complex)
    if freqs.ndim != 1 or strain.shape != freqs.shape:
        raise ValueError("frequencies and strain must be same-shaped 1-D arrays")
    if freqs.size < 5:
        raise ValueError("phase alignment requires at least five frequency samples")
    if reference_frequency_hz is None:
        valid = freqs[freqs > 0.0]
        if valid.size == 0:
            raise ValueError("no positive frequencies for phase alignment")
        reference_frequency_hz = float(np.sqrt(valid[0] * valid[-1]))
    reference_frequency_hz = float(reference_frequency_hz)
    if not (freqs.min() <= reference_frequency_hz <= freqs.max()):
        raise ValueError("reference frequency lies outside the band")

    phase = np.unwrap(np.angle(strain))
    reference_index = int(np.argmin(np.abs(freqs - reference_frequency_hz)))
    half_window = max(2, min(freqs.size // 20, 50))
    lo = max(0, reference_index - half_window)
    hi = min(freqs.size, reference_index + half_window + 1)
    if hi - lo < 2:
        hi = min(freqs.size, lo + 2)
    slope = float(
        np.polyfit(freqs[lo:hi] - reference_frequency_hz, phase[lo:hi], 1)[0]
    )
    # The reference frequency generally lies between FFT bins.  Remove the
    # constant phase at the reference itself, using the same local linear fit,
    # rather than at the nearest bin.  This makes a pure linear phase align to
    # zero at every frequency.
    phase_at_reference = float(
        phase[reference_index] - slope * (freqs[reference_index] - reference_frequency_hz)
    )
    aligned = phase - phase_at_reference - slope * (freqs - reference_frequency_hz)
    return PhaseAlignment(
        frequencies_hz=freqs,
        phase_rad=aligned,
        reference_frequency_hz=reference_frequency_hz,
        phase_at_reference_rad=phase_at_reference,
        phase_slope_rad_per_hz=slope,
    )


def comparison_metrics(
    reference: WaveformResult,
    other: WaveformResult,
) -> dict[str, float]:
    """Unweighted diagnostic differences after phase/group-delay alignment."""
    freqs_ref, hp_ref, _hc_ref = reference.active_band()
    freqs_other, hp_other, _hc_other = other.active_band()
    if hp_ref.shape != hp_other.shape or not np.allclose(freqs_ref, freqs_other):
        raise ValueError("comparison metrics require a common active frequency grid")

    aligned_ref = phase_alignment(freqs_ref, hp_ref)
    aligned_other = phase_alignment(freqs_other, hp_other)
    amplitude_ref = np.abs(hp_ref)
    amplitude_other = np.abs(hp_other)
    if not np.all(np.isfinite(amplitude_ref)) or not np.all(np.isfinite(amplitude_other)):
        raise ValueError("non-finite amplitude in comparison")
    # Near-zero edge bins (e.g. a hard frequency taper) must not turn a log
    # amplitude metric into infinity.  Compare only bins with meaningful power
    # in both waveforms.
    threshold_ref = max(float(np.max(amplitude_ref)) * 1e-6, 1e-300)
    threshold_other = max(float(np.max(amplitude_other)) * 1e-6, 1e-300)
    mask = (amplitude_ref > threshold_ref) & (amplitude_other > threshold_other)
    if np.count_nonzero(mask) < 5:
        raise ValueError("fewer than five frequency bins are usable for comparison metrics")
    phase_difference = aligned_other.phase_rad[mask] - aligned_ref.phase_rad[mask]
    log_amplitude_difference = np.log(amplitude_other[mask]) - np.log(amplitude_ref[mask])
    relative_amplitude_difference = (
        amplitude_other[mask] - amplitude_ref[mask]
    ) / amplitude_ref[mask]
    return {
        "phase_rms_rad": float(np.sqrt(np.mean(phase_difference**2))),
        "phase_max_abs_rad": float(np.max(np.abs(phase_difference))),
        "log_amplitude_rms": float(np.sqrt(np.mean(log_amplitude_difference**2))),
        "relative_amplitude_rms": float(np.sqrt(np.mean(relative_amplitude_difference**2))),
        "reference_frequency_hz": float(aligned_ref.reference_frequency_hz),
        "frequency_count": float(np.count_nonzero(mask)),
    }
