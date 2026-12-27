"""PSD-weighted SNR for source-frame single-channel analysis."""
from __future__ import annotations

from dataclasses import dataclass
from typing import Any

import numpy as np

from core.detector import compute_detector_psd


@dataclass(frozen=True)
class SnrResult:
    snr: float
    snr_squared: float
    detector: str
    detector_label: str
    tdi: str
    mode: str
    delta_f_hz: float
    frequency_count: int
    frequency_min_hz: float
    frequency_max_hz: float
    psd_source: str
    convention: str


def snr_from_active_band(
    hp_active: np.ndarray,
    hc_active: np.ndarray,
    psd_active: np.ndarray,
    *,
    delta_f_hz: float,
    frequencies_hz: np.ndarray | None = None,
    detector: str = "lisa",
    detector_label: str = "LISA",
    tdi: str = "sky-averaged",
    mode: str = "plus",
    psd_source: str = "",
) -> SnrResult:
    """Compute 4 * sum(|h|^2 / S_n) * df on already-selected active bins."""
    if mode not in {"plus", "both"}:
        raise ValueError("mode must be 'plus' or 'both'")
    hp = np.asarray(hp_active, dtype=np.complex128)
    hc = np.asarray(hc_active, dtype=np.complex128)
    psd = np.asarray(psd_active, dtype=float)
    if hp.shape != hc.shape or hp.shape != psd.shape:
        raise ValueError("waveform and PSD arrays must have the same active shape")
    if hp.size == 0:
        return SnrResult(
            snr=0.0, snr_squared=0.0, detector=detector, detector_label=detector_label, tdi=tdi,
            mode=mode, delta_f_hz=float(delta_f_hz), frequency_count=0,
            frequency_min_hz=float("nan"), frequency_max_hz=float("nan"),
            psd_source=psd_source, convention="4*sum(|h|^2/S_n)*df; source-frame single channel",
        )
    if np.any(psd <= 0.0) or not np.all(np.isfinite(psd)):
        raise ValueError("active-band PSD must be positive and finite")
    power = np.abs(hp) ** 2
    if mode == "both":
        power = power + np.abs(hc) ** 2
    snr_squared = float(4.0 * np.sum(power / psd) * float(delta_f_hz))
    snr = float(np.sqrt(max(snr_squared, 0.0)))
    if frequencies_hz is not None:
        freq = np.asarray(frequencies_hz, dtype=float)
        f_min = float(freq.min()) if freq.size else float("nan")
        f_max = float(freq.max()) if freq.size else float("nan")
    else:
        f_min = f_max = float("nan")
    return SnrResult(
        snr=snr,
        snr_squared=snr_squared,
        detector=detector,
        detector_label=detector_label,
        tdi=tdi,
        mode=mode,
        delta_f_hz=float(delta_f_hz),
        frequency_count=int(hp.size),
        frequency_min_hz=f_min,
        frequency_max_hz=f_max,
        psd_source=psd_source,
        convention=(
            "4*sum(|h|^2/S_n)*df, one-sided PSD, source-frame single-channel; "
            "no antenna response/TDI waveform response"
        ),
    )


def snr_for_detector(
    waveform: Any,
    detector_key: str = "lisa",
    *,
    mode: str = "plus",
    tdi: str = "sky-averaged",
    arm_length_m: float | None = None,
    acc_noise_level: float | None = None,
    oms_noise_level: float | None = None,
) -> SnrResult:
    """PSD-weighted SNR for a WaveformResult or LensedWaveform."""
    psd_result = compute_detector_psd(
        detector_key,
        waveform.grid,
        tdi=tdi,
        arm_length_m=arm_length_m,
        acc_noise_level=acc_noise_level,
        oms_noise_level=oms_noise_level,
    )
    active_mask = waveform.band_mask
    frequencies, hp_active, hc_active = waveform.active_band()
    psd_active = psd_result.psd[active_mask]
    return snr_from_active_band(
        hp_active,
        hc_active,
        psd_active,
        delta_f_hz=waveform.grid.delta_f_hz,
        frequencies_hz=frequencies,
        detector=detector_key,
        detector_label=psd_result.label,
        tdi=psd_result.tdi,
        mode=mode,
        psd_source=psd_result.source,
    )
