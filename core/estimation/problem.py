"""Fixed-source lens-parameter inference problem for PSO and Bilby.

The source waveform, detector PSD and grid are held fixed.  Only the lens
scale parameter and the dimensionless source position are searched.  Scale
parameters (M_L for a point mass, sigma_v for SIS) are searched in log10;
the dimensionless y is linear.  This is the first-version 2-D lens inference
setup requested by the project.
"""
from __future__ import annotations

from dataclasses import dataclass
from typing import Any

import numpy as np

from core.analysis import snr_from_active_band
from core.detector import PSDResult, compute_detector_psd
from core.lens import (
    LensedWaveform,
    LensModel,
    PointMassLens,
    PointMassLensParameters,
    SISLens,
    SISLensParameters,
)
from core.waveform import WaveformResult

# Used only for SIS candidates that fall outside the numerically valid
# two-image/timing regime; such candidates must never be preferred by PSO or
# Bilby merely because a wrapped fringe happens to fit the data.
_SIS_INVALID_CHI2 = 1.0e30


@dataclass(frozen=True)
class SearchParameter:
    name: str
    label: str
    low: float
    high: float
    truth: float
    log10: bool

    def to_search(self, physical: float) -> float:
        return float(np.log10(physical)) if self.log10 else float(physical)

    def from_search(self, value: float) -> float:
        return float(10.0 ** value) if self.log10 else float(value)

    @property
    def search_low(self) -> float:
        return self.to_search(self.low)

    @property
    def search_high(self) -> float:
        return self.to_search(self.high)

    @property
    def search_truth(self) -> float:
        return self.to_search(self.truth)

    @property
    def bounds(self) -> tuple[float, float]:
        return self.search_low, self.search_high


@dataclass
class LensingEstimationProblem:
    lens_kind: str
    source: WaveformResult
    lens_model: LensModel
    true_parameters: PointMassLensParameters | SISLensParameters
    search_parameters: tuple[SearchParameter, ...]
    psd_result: PSDResult
    frequencies_hz: np.ndarray
    psd_active: np.ndarray
    unlensed_hp_fd: np.ndarray
    unlensed_hc_fd: np.ndarray
    signal_hp_fd: np.ndarray
    signal_hc_fd: np.ndarray
    data_hp_fd: np.ndarray
    data_hc_fd: np.ndarray
    delta_f_hz: float
    mode: str
    noise_enabled: bool
    noise_seed: int | None
    true_lensed: LensedWaveform
    frequency_stride: int = 1
    timing_diagnostics: dict[str, Any] | None = None

    @property
    def parameter_names(self) -> tuple[str, ...]:
        return tuple(parameter.name for parameter in self.search_parameters)

    @property
    def bounds(self) -> np.ndarray:
        return np.asarray([parameter.bounds for parameter in self.search_parameters], dtype=float)

    @property
    def true_vector(self) -> np.ndarray:
        return np.asarray(
            [parameter.search_truth for parameter in self.search_parameters], dtype=float
        )

    @property
    def true_physical_parameters(self) -> tuple[float, ...]:
        return tuple(parameter.truth for parameter in self.search_parameters)

    def _vector(self, vector: np.ndarray | list[float]) -> np.ndarray:
        values = np.asarray(vector, dtype=float)
        if values.shape != (len(self.search_parameters),):
            raise ValueError("parameter vector has the wrong length")
        return values

    def lens_parameters_from_vector(self, vector: np.ndarray | list[float]):
        values = self._vector(vector)
        physical = {
            parameter.name: parameter.from_search(float(value))
            for parameter, value in zip(self.search_parameters, values)
        }
        if self.lens_kind == "point_mass":
            return PointMassLensParameters(
                mass_lens_msun=physical["log10_mass_lens_msun"],
                source_position_y=physical["source_position_y"],
                z_lens=float(self.true_parameters.z_lens),
            )
        return SISLensParameters(
            sigma_v_kms=physical["log10_sigma_v_kms"],
            source_position_y=physical["source_position_y"],
            z_lens=float(self.true_parameters.z_lens),
            d_l_mpc=float(self.true_parameters.d_l_mpc),
            d_s_mpc=float(self.true_parameters.d_s_mpc),
            d_ls_mpc=float(self.true_parameters.d_ls_mpc),
        )

    def model_components(self, vector: np.ndarray | list[float]) -> tuple[np.ndarray, np.ndarray]:
        parameters = self.lens_parameters_from_vector(vector)
        response = self.lens_model.amplification(self.frequencies_hz, parameters)
        factor = response.amplification
        return self.unlensed_hp_fd * factor, self.unlensed_hc_fd * factor

    def chi2(self, vector: np.ndarray | list[float]) -> float:
        if self.lens_kind == "sis":
            parameters = self.lens_parameters_from_vector(vector)
            timing = self.lens_model.timing_diagnostics(
                parameters,
                self.delta_f_hz,
                effective_delta_f_hz=self.delta_f_hz * self.frequency_stride,
            )
            if timing["sis_alias_risk"] or timing["sis_fringe_resolved"] is False:
                return _SIS_INVALID_CHI2
        hp_model, hc_model = self.model_components(vector)
        residual_hp = self.data_hp_fd - hp_model
        residual_hc = self.data_hc_fd - hc_model
        power = np.abs(residual_hp) ** 2
        if self.mode == "both":
            power = power + np.abs(residual_hc) ** 2
        return float(4.0 * np.sum(power / self.psd_active) * self.delta_f_hz)

    def noise_chi2(self) -> float:
        power = np.abs(self.data_hp_fd) ** 2
        if self.mode == "both":
            power = power + np.abs(self.data_hc_fd) ** 2
        return float(4.0 * np.sum(power / self.psd_active) * self.delta_f_hz)

    @property
    def _log_likelihood_normalisation(self) -> float:
        # For a one-sided PSD the real and imaginary parts of each complex
        # Fourier noise sample have variance S_n(f) / (4 * delta_f).  The
        # chi-square uses 4 * delta_f * |r|^2 / S_n, which is |r|^2 /
        # variance for both components.  The likelihood normalisation must use
        # the same variance.
        variance = self.psd_active / (4.0 * self.delta_f_hz)
        normalisation = float(-np.sum(np.log(2.0 * np.pi * variance)))
        return 2.0 * normalisation if self.mode == "both" else normalisation

    def log_likelihood(self, vector: np.ndarray | list[float]) -> float:
        return -0.5 * self.chi2(vector) + self._log_likelihood_normalisation

    def noise_log_likelihood(self) -> float:
        return -0.5 * self.noise_chi2() + self._log_likelihood_normalisation

    def log_likelihood_ratio(self, vector: np.ndarray | list[float]) -> float:
        return self.log_likelihood(vector) - self.noise_log_likelihood()

    def true_snr(self) -> float:
        result = snr_from_active_band(
            self.signal_hp_fd,
            self.signal_hc_fd,
            self.psd_active,
            delta_f_hz=self.delta_f_hz,
            frequencies_hz=self.frequencies_hz,
            detector=self.psd_result.detector,
            detector_label=self.psd_result.label,
            tdi=self.psd_result.tdi,
            mode=self.mode,
            psd_source=self.psd_result.source,
        )
        return result.snr

    def summary(self) -> dict[str, Any]:
        return {
            "lens_kind": self.lens_kind,
            "source_template": self.source.template,
            "detector": self.psd_result.detector,
            "detector_label": self.psd_result.label,
            "psd_parameters": self.psd_result.parameters,
            "psd_source": self.psd_result.source,
            "mode": self.mode,
            "noise_enabled": self.noise_enabled,
            "noise_seed": self.noise_seed,
            "frequency_stride": int(self.frequency_stride),
            "parameters": [
                {
                    "name": p.name,
                    "label": p.label,
                    "physical_bounds": [p.low, p.high],
                    "truth_physical": p.truth,
                    "search_bounds": [p.search_low, p.search_high],
                    "search_truth": p.search_truth,
                    "log10": p.log10,
                }
                for p in self.search_parameters
            ],
            "grid": {
                "f_lower_hz": float(self.frequencies_hz[0]),
                "f_upper_hz": float(self.frequencies_hz[-1]),
                "active_bins": int(self.frequencies_hz.size),
                "delta_f_hz": float(self.delta_f_hz),
            },
            "true_snr": self.true_snr(),
            "noise_chi2": self.noise_chi2(),
            "timing_diagnostics": self.timing_diagnostics,
            "sis_invalid_candidate_chi2": _SIS_INVALID_CHI2 if self.lens_kind == "sis" else None,
        }


def _lens_scale_bounds(lens_kind: str, mass_bounds_msun, sigma_bounds_kms) -> tuple[SearchParameter, ...]:
    if lens_kind == "point_mass":
        low, high = mass_bounds_msun
        return (
            SearchParameter(
                "log10_mass_lens_msun", "log10(M_L / M☉)", float(low), float(high), 1.0, True
            ),
            SearchParameter("source_position_y", "y", 0.05, 5.0, 1.0, False),
        )
    low, high = sigma_bounds_kms
    return (
        SearchParameter(
            "log10_sigma_v_kms", "log10(σ_v / km s⁻¹)", float(low), float(high), 200.0, True
        ),
        SearchParameter("source_position_y", "y", 0.05, 5.0, 0.5, False),
    )


def build_lensing_problem(
    lens_kind: str,
    source: WaveformResult,
    *,
    true_mass_lens_msun: float = 1.0e8,
    true_sigma_v_kms: float = 20.0,
    true_y: float = 1.0,
    mass_bounds_msun: tuple[float, float] = (1.0e6, 1.0e10),
    sigma_bounds_kms: tuple[float, float] = (10.0, 1000.0),
    y_bounds: tuple[float, float] = (0.05, 5.0),
    true_z_lens: float = 0.0,
    true_d_l_mpc: float = 1000.0,
    true_d_s_mpc: float = 2000.0,
    true_d_ls_mpc: float = 1000.0,
    detector_key: str = "lisa",
    detector_parameters: dict[str, Any] | None = None,
    mode: str = "plus",
    noise: bool = True,
    noise_seed: int | None = 1234,
    frequency_stride: int = 1,
) -> LensingEstimationProblem:
    if lens_kind not in {"point_mass", "sis"}:
        raise ValueError("lens_kind must be 'point_mass' or 'sis'")
    if mode not in {"plus", "both"}:
        raise ValueError("mode must be 'plus' or 'both'")
    if int(frequency_stride) < 1:
        raise ValueError("frequency_stride must be a positive integer")
    if y_bounds[0] <= 0.0 or y_bounds[0] >= y_bounds[1]:
        raise ValueError("y bounds must be positive and ordered")
    if not y_bounds[0] <= true_y <= y_bounds[1]:
        raise ValueError("true y lies outside the search bounds")
    params = _lens_scale_bounds(lens_kind, mass_bounds_msun, sigma_bounds_kms)
    params = (params[0], SearchParameter(
        "source_position_y", "y", float(y_bounds[0]), float(y_bounds[1]), float(true_y), False
    ))
    scale = params[0]
    if lens_kind == "point_mass":
        true_scale = float(true_mass_lens_msun)
    else:
        true_scale = float(true_sigma_v_kms)
    if not (scale.low <= true_scale <= scale.high):
        raise ValueError("true lens scale lies outside the search bounds")
    params = (
        SearchParameter(scale.name, scale.label, scale.low, scale.high, true_scale, True),
        params[1],
    )

    if lens_kind == "point_mass":
        true_parameters = PointMassLensParameters(
            mass_lens_msun=true_scale, source_position_y=true_y, z_lens=float(true_z_lens)
        )
        lens_model: LensModel = PointMassLens()
    else:
        true_parameters = SISLensParameters(
            sigma_v_kms=true_scale,
            source_position_y=true_y,
            z_lens=float(true_z_lens),
            d_l_mpc=float(true_d_l_mpc),
            d_s_mpc=float(true_d_s_mpc),
            d_ls_mpc=float(true_d_ls_mpc),
        )
        lens_model = SISLens()
    lens_model.validate(true_parameters)
    timing_diagnostics = None
    if lens_kind == "sis":
        timing_diagnostics = lens_model.timing_diagnostics(
            true_parameters,
            source.grid.delta_f_hz,
            effective_delta_f_hz=source.grid.delta_f_hz * int(frequency_stride),
        )
        if timing_diagnostics["sis_alias_risk"] or timing_diagnostics["sis_fringe_resolved"] is False:
            raise ValueError(" ".join(timing_diagnostics["sis_timing_messages"]))
    psd_result = compute_detector_psd(
        detector_key, source.grid, **(detector_parameters or {})
    )
    true_lensed = lens_model.apply(source, true_parameters)
    all_frequencies, all_true_hp, all_true_hc = true_lensed.active_band()
    all_psd_active = psd_result.psd[source.band_mask]
    if frequency_stride < 1:
        raise ValueError("frequency_stride must be a positive integer")
    subset = np.arange(0, all_frequencies.size, int(frequency_stride))
    if subset.size < 10:
        raise ValueError("frequency_stride leaves fewer than 10 active frequency bins")
    frequencies = all_frequencies[subset]
    true_hp = all_true_hp[subset]
    true_hc = all_true_hc[subset]
    psd_active = all_psd_active[subset]

    if noise:
        if noise_seed is None:
            raise ValueError("noise_seed is required when noise is enabled")
        rng = np.random.default_rng(int(noise_seed))
        # PyCBC's one-sided PSD convention: each real/imaginary component of a
        # complex frequency-domain noise sample has variance S_n(f)/(4*df).
        # Reference: https://pycbc.org/pycbc/latest/html/_modules/pycbc/noise/gaussian.html
        sigma = np.sqrt(psd_active / (4.0 * source.grid.delta_f_hz))
        noise_hp = sigma * (rng.normal(size=frequencies.size) + 1j * rng.normal(size=frequencies.size))
        data_hp = true_hp + noise_hp
        if mode == "both":
            noise_hc = sigma * (
                rng.normal(size=frequencies.size) + 1j * rng.normal(size=frequencies.size)
            )
            data_hc = true_hc + noise_hc
        else:
            data_hc = true_hc.copy()
    else:
        data_hp = true_hp.copy()
        data_hc = true_hc.copy()

    unlensed_f, unlensed_hp, unlensed_hc = source.active_band()
    if unlensed_f.shape != all_frequencies.shape:
        raise ValueError("source and lensed active grids do not agree")
    unlensed_hp = unlensed_hp[subset]
    unlensed_hc = unlensed_hc[subset]
    return LensingEstimationProblem(
        lens_kind=lens_kind,
        source=source,
        lens_model=lens_model,
        true_parameters=true_parameters,
        search_parameters=params,
        psd_result=psd_result,
        frequencies_hz=frequencies,
        psd_active=psd_active,
        unlensed_hp_fd=unlensed_hp,
        unlensed_hc_fd=unlensed_hc,
        signal_hp_fd=true_hp,
        signal_hc_fd=true_hc,
        data_hp_fd=data_hp,
        data_hc_fd=data_hc,
        delta_f_hz=float(source.grid.delta_f_hz),
        mode=mode,
        noise_enabled=bool(noise),
        noise_seed=noise_seed,
        true_lensed=true_lensed,
        frequency_stride=int(frequency_stride),
        timing_diagnostics=timing_diagnostics,
    )
