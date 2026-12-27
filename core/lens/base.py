"""Shared lens-model interface and lensed-waveform container."""
from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from typing import Any, Mapping

import numpy as np

from core.waveform.models import WaveformResult
from core.waveform.transform import synthesize_time_domain


@dataclass(frozen=True)
class LensResponse:
    frequencies_hz: np.ndarray
    amplification: np.ndarray
    diagnostics: dict[str, Any] = field(default_factory=dict)

    @property
    def amplitude(self) -> np.ndarray:
        return np.abs(self.amplification)

    @property
    def phase(self) -> np.ndarray:
        return np.angle(self.amplification)


@dataclass
class LensedWaveform:
    """Unlensed source waveform plus the lensed polarizations on its grid."""

    lens_name: str
    parameters: Mapping[str, Any]
    unlensed: WaveformResult
    amplification: LensResponse
    hp_fd: np.ndarray
    hc_fd: np.ndarray
    hp_td: np.ndarray
    hc_td: np.ndarray
    times_s: np.ndarray
    diagnostics: dict[str, Any] = field(default_factory=dict)

    @property
    def frequencies_hz(self) -> np.ndarray:
        return self.unlensed.frequencies_hz

    @property
    def band_mask(self) -> np.ndarray:
        return self.unlensed.band_mask

    @property
    def template(self) -> str:
        return self.unlensed.template

    @property
    def grid(self):
        return self.unlensed.grid

    def active_band(self) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
        mask = self.band_mask
        return self.frequencies_hz[mask], self.hp_fd[mask], self.hc_fd[mask]


class LensModel(ABC):
    """Base contract for wave-optics lens models."""

    name: str = "lens"
    label: str = "Lens"

    @abstractmethod
    def validate(self, parameters: Any) -> None:
        """Raise a clear error for invalid lens parameters."""

    @abstractmethod
    def amplification(self, frequencies_hz: np.ndarray, parameters: Any) -> LensResponse:
        """Compute complex F(f) on the supplied active frequency samples."""

    def apply(self, waveform: WaveformResult, parameters: Any) -> LensedWaveform:
        """Apply F(f) to both polarizations on the waveform's active band."""
        active_frequencies, active_hp, active_hc = waveform.active_band()
        response = self.amplification(active_frequencies, parameters)
        if response.frequencies_hz.shape != active_frequencies.shape or not np.allclose(
            response.frequencies_hz, active_frequencies
        ):
            raise ValueError("lens response frequencies do not match the waveform band")
        factor = np.asarray(response.amplification, dtype=np.complex128)
        if factor.shape != active_hp.shape:
            raise ValueError("lens amplification shape does not match the active band")
        if not np.all(np.isfinite(factor)):
            raise ValueError("lens amplification contains non-finite values")

        mask = waveform.band_mask
        hp_fd = np.array(waveform.hp_fd, dtype=np.complex128, copy=True)
        hc_fd = np.array(waveform.hc_fd, dtype=np.complex128, copy=True)
        hp_fd[mask] = hp_fd[mask] * factor
        hc_fd[mask] = hc_fd[mask] * factor

        epoch = float(waveform.metadata.get("time_epoch_s", waveform.times_s[0]))
        hp_td, hc_td = synthesize_time_domain(hp_fd, hc_fd, waveform.grid, epoch)
        times = epoch + np.arange(waveform.grid.n_time, dtype=float) * waveform.grid.delta_t_s
        return LensedWaveform(
            lens_name=self.name,
            parameters=parameters.as_dict() if hasattr(parameters, "as_dict") else dict(parameters),
            unlensed=waveform,
            amplification=response,
            hp_fd=hp_fd,
            hc_fd=hc_fd,
            hp_td=hp_td,
            hc_td=hc_td,
            times_s=times,
            diagnostics=dict(response.diagnostics),
        )
