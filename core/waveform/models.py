"""Unified waveform request/result models and canonical frequency/time grids."""
from __future__ import annotations

import math
from dataclasses import dataclass, field
from typing import Any

import numpy as np


class WaveformError(RuntimeError):
    """Base class for waveform errors shown to callers and the UI."""


class WaveformValidationError(WaveformError):
    """The request is invalid or unsupported for the selected template."""


class WaveformUnavailableError(WaveformError):
    """A required runtime package or external data resource is unavailable."""


class WaveformSamplingError(WaveformError):
    """The requested time/frequency sampling cannot represent the waveform."""


class WaveformGenerationError(WaveformError):
    """PyCBC/LALSuite failed to generate the requested waveform."""


@dataclass(frozen=True)
class BinaryParameters:
    mass1_msun: float
    mass2_msun: float
    distance_mpc: float
    inclination_rad: float
    coa_phase_rad: float = 0.0
    spin1x: float = 0.0
    spin1y: float = 0.0
    spin1z: float = 0.0
    spin2x: float = 0.0
    spin2y: float = 0.0
    spin2z: float = 0.0

    @property
    def total_mass_msun(self) -> float:
        return self.mass1_msun + self.mass2_msun

    @property
    def chirp_mass_msun(self) -> float:
        m1 = self.mass1_msun
        m2 = self.mass2_msun
        return (m1 * m2) ** 0.6 / (m1 + m2) ** 0.2

    def as_dict(self) -> dict[str, float]:
        return {
            "mass1_msun": float(self.mass1_msun),
            "mass2_msun": float(self.mass2_msun),
            "distance_mpc": float(self.distance_mpc),
            "inclination_rad": float(self.inclination_rad),
            "coa_phase_rad": float(self.coa_phase_rad),
            "spin1x": float(self.spin1x),
            "spin1y": float(self.spin1y),
            "spin1z": float(self.spin1z),
            "spin2x": float(self.spin2x),
            "spin2y": float(self.spin2y),
            "spin2z": float(self.spin2z),
        }


@dataclass(frozen=True)
class WaveformGrid:
    """Self-consistent analysis grid.

    The frequency band of interest is sampled at ``delta_f`` up to
    ``floor(f_final / delta_f)``.  The full FFT grid is zero-padded so that its
    Nyquist frequency is ``nyquist_factor`` times the active band top.  A factor
    of at least two avoids a complex-valued Nyquist bin in the inverse
    transform.  The corresponding time step is derived, not independently
    specified, so that ``delta_f = 1 / (n_time * delta_t)`` exactly.
    """

    f_lower_hz: float
    f_final_hz: float
    delta_f_hz: float
    nyquist_factor: int = 2

    def __post_init__(self) -> None:
        values = (self.f_lower_hz, self.f_final_hz, self.delta_f_hz)
        if not all(isinstance(v, (int, float)) and math.isfinite(float(v)) for v in values):
            raise ValueError("grid frequencies and delta_f must be finite numbers")
        if self.f_lower_hz <= 0.0:
            raise ValueError("f_lower_hz must be positive")
        if self.delta_f_hz <= 0.0:
            raise ValueError("delta_f_hz must be positive")
        if self.f_final_hz <= self.f_lower_hz:
            raise ValueError("f_final_hz must be greater than f_lower_hz")
        if isinstance(self.nyquist_factor, bool) or not isinstance(self.nyquist_factor, int):
            raise ValueError("nyquist_factor must be an integer")
        if self.nyquist_factor < 2:
            raise ValueError("nyquist_factor must be at least 2")
        if self.n_band < 1:
            raise ValueError("the requested band contains no positive-frequency grid point")
        if math.ceil(self.f_lower_hz / self.delta_f_hz) > self.n_band:
            raise ValueError("f_lower_hz lies above the sampled frequency band")
        if self.f_nyquist_hz <= self.f_final_hz:
            raise ValueError("the zero-padded FFT grid does not extend above the requested band")

    @property
    def n_band(self) -> int:
        """Highest active frequency index (the active top may be below f_final)."""
        return int(math.floor(self.f_final_hz / self.delta_f_hz))

    @property
    def n_freq_band(self) -> int:
        return self.n_band + 1

    @property
    def n_time(self) -> int:
        return 2 * self.nyquist_factor * self.n_band

    @property
    def n_freq_full(self) -> int:
        return self.nyquist_factor * self.n_band + 1

    @property
    def duration_s(self) -> float:
        return 1.0 / self.delta_f_hz

    @property
    def delta_t_s(self) -> float:
        return 1.0 / (self.n_time * self.delta_f_hz)

    @property
    def f_nyquist_hz(self) -> float:
        return (self.n_time / 2.0) * self.delta_f_hz

    @property
    def f_active_max_hz(self) -> float:
        return self.n_band * self.delta_f_hz

    def frequencies_hz(self) -> np.ndarray:
        return np.arange(self.n_freq_full, dtype=float) * self.delta_f_hz

    def active_mask(self) -> np.ndarray:
        freqs = self.frequencies_hz()
        return (freqs >= self.f_lower_hz) & (freqs <= self.f_final_hz)

    def times_s(self, epoch_s: float = 0.0) -> np.ndarray:
        return epoch_s + np.arange(self.n_time, dtype=float) * self.delta_t_s

    def as_dict(self) -> dict[str, Any]:
        return {
            "f_lower_hz": float(self.f_lower_hz),
            "f_final_hz": float(self.f_final_hz),
            "delta_f_hz": float(self.delta_f_hz),
            "nyquist_factor": int(self.nyquist_factor),
            "f_active_max_hz": float(self.f_active_max_hz),
            "f_nyquist_hz": float(self.f_nyquist_hz),
            "delta_t_s": float(self.delta_t_s),
            "duration_s": float(self.duration_s),
            "n_band": int(self.n_band),
            "n_freq_band": int(self.n_freq_band),
            "n_freq_full": int(self.n_freq_full),
            "n_time": int(self.n_time),
        }


@dataclass(frozen=True)
class WaveformRequest:
    template: str
    parameters: BinaryParameters
    grid: WaveformGrid
    allow_adaptive_sampling: bool = True
    max_nyquist_factor: int = 16

    def as_dict(self) -> dict[str, Any]:
        return {
            "template": self.template,
            "parameters": self.parameters.as_dict(),
            "grid": self.grid.as_dict(),
            "allow_adaptive_sampling": bool(self.allow_adaptive_sampling),
            "max_nyquist_factor": int(self.max_nyquist_factor),
        }


@dataclass
class WaveformResult:
    """Generated waveform with both time- and frequency-domain content.

    The frequency-domain arrays are band-limited and zero-padded to
    ``grid.n_freq_full``.  The time-domain arrays have ``grid.n_time`` samples;
    the time coordinate preserves the native PyCBC epoch/convention.  For a
    time-domain-native template, ``hp_fd``/``hc_fd`` are the band-limited FFT of
    the native time series.  For a frequency-domain-native template,
    ``hp_td``/``hc_td`` are the PyCBC inverse transform of the band-limited
    spectrum.  The metadata records which conversion was used.
    """

    template: str
    category: str
    native_domain: str
    parameters: BinaryParameters
    requested_grid: WaveformGrid
    grid: WaveformGrid
    frequencies_hz: np.ndarray
    hp_fd: np.ndarray
    hc_fd: np.ndarray
    times_s: np.ndarray
    hp_td: np.ndarray
    hc_td: np.ndarray
    band_mask: np.ndarray
    metadata: dict[str, Any] = field(default_factory=dict)
    generation_seconds: float = 0.0
    warnings: tuple[str, ...] = ()

    def __post_init__(self) -> None:
        n_freq = self.grid.n_freq_full
        n_time = self.grid.n_time
        if self.frequencies_hz.shape != (n_freq,):
            raise ValueError("frequencies_hz has an inconsistent length")
        if self.times_s.shape != (n_time,):
            raise ValueError("times_s has an inconsistent length")
        if self.band_mask.shape != (n_freq,):
            raise ValueError("band_mask has an inconsistent length")
        for label, arr in (("hp_fd", self.hp_fd), ("hc_fd", self.hc_fd)):
            if arr.shape != (n_freq,):
                raise ValueError(f"{label} has an inconsistent length")
        for label, arr in (("hp_td", self.hp_td), ("hc_td", self.hc_td)):
            if arr.shape != (n_time,):
                raise ValueError(f"{label} has an inconsistent length")

    def active_band(self) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
        """Return (frequencies, hp, hc) restricted to the active band."""
        mask = self.band_mask
        return self.frequencies_hz[mask], self.hp_fd[mask], self.hc_fd[mask]

    @property
    def is_frequency_native(self) -> bool:
        return self.native_domain == "fd"

    @property
    def active_sample_count(self) -> int:
        return int(np.count_nonzero(self.band_mask))

    def summary(self) -> dict[str, Any]:
        return {
            "template": self.template,
            "category": self.category,
            "native_domain": self.native_domain,
            "n_freq_full": int(self.grid.n_freq_full),
            "n_freq_band": int(self.active_sample_count),
            "n_time": int(self.grid.n_time),
            "f_lower_hz": float(self.grid.f_lower_hz),
            "f_active_max_hz": float(self.grid.f_active_max_hz),
            "f_nyquist_hz": float(self.grid.f_nyquist_hz),
            "delta_f_hz": float(self.grid.delta_f_hz),
            "delta_t_s": float(self.grid.delta_t_s),
            "duration_s": float(self.grid.duration_s),
            "nyquist_factor": int(self.grid.nyquist_factor),
            "generation_seconds": float(self.generation_seconds),
            "pycbc_seconds": float(self.metadata.get("pycbc_seconds", float("nan"))),
            "conversion_seconds": float(self.metadata.get("conversion_seconds", float("nan"))),
            "pycbc_import_seconds": float(self.metadata.get("pycbc_import_seconds", float("nan"))),
            "warnings": list(self.warnings),
        }
