"""Space-detector PSDs based on PyCBC's analytical TDI models.

The curves are one-sided TDI-1.5/2.0 X-channel PSDs in strain^2/Hz.  They are
used here as PSD weighting curves for a source-frame single-channel analysis;
no sky-position antenna response or full TDI waveform response is applied in
version 1.  Source references are carried in the returned metadata.
"""
from __future__ import annotations

from dataclasses import dataclass
from typing import Any

import numpy as np

from core.waveform.models import WaveformGrid


@dataclass(frozen=True)
class DetectorSpec:
    key: str
    label: str
    short: str
    source: str
    description: str
    arm_length_m: float | None
    acc_noise_level: float | None
    oms_noise_level: float | None
    tdi_default: str = "1.5"


DETECTORS = (
    DetectorSpec(
        "lisa",
        "LISA",
        "LISA",
        "PyCBC analytical_space: sensitivity_curve_lisa_scird (LISA-LCST-SGS-TN-001, Eq. 114)",
        "Sky- and polarization-averaged effective one-sided PSD (SciRD curve).",
        2.5e9,
        3.0e-15,
        15.0e-12,
    ),
    DetectorSpec(
        "taiji",
        "太极 (Taiji)",
        "Taiji",
        "PyCBC analytical_space: sensitivity_curve_taiji_analytical (Ruan et al. 2020; PRD 107, 064021)",
        "Sky- and polarization-averaged effective one-sided PSD with the approximate six-link response.",
        3.0e9,
        3.0e-15,
        8.0e-12,
    ),
    DetectorSpec(
        "tianqin",
        "天琴 (TianQin)",
        "TianQin",
        "PyCBC analytical_space: sensitivity_curve_tianqin_analytical (Luo et al. 2016; PRD 102, 063021)",
        "Sky- and polarization-averaged effective one-sided PSD with the TianQin response fit.",
        float(np.sqrt(3.0) * 1e8),
        1.0e-15,
        1.0e-12,
    ),
    DetectorSpec(
        "custom",
        "自定义探测器（可调噪声与臂长的有效 TDI PSD）",
        "Custom",
        "User-selected arm length, acceleration noise and OMS noise passed into the analytical effective-response formula.",
        "Custom effective TDI sensitivity; every override is recorded in the result metadata.",
        None,
        None,
        None,
    ),
)
DETECTOR_BY_KEY = {spec.key: spec for spec in DETECTORS}
DETECTOR_KEYS = tuple(spec.key for spec in DETECTORS)


@dataclass(frozen=True)
class PSDResult:
    detector: str
    label: str
    frequencies_hz: np.ndarray
    psd: np.ndarray
    tdi: str
    source: str
    parameters: dict[str, Any]
    notes: str

    @property
    def asd(self) -> np.ndarray:
        return np.sqrt(np.maximum(self.psd, 0.0))

    def active(self, mask: np.ndarray) -> np.ndarray:
        return self.psd[np.asarray(mask, dtype=bool)]


def compute_detector_psd(
    detector_key: str,
    grid: WaveformGrid,
    *,
    tdi: str = "sky-averaged",
    arm_length_m: float | None = None,
    acc_noise_level: float | None = None,
    oms_noise_level: float | None = None,
) -> PSDResult:
    """Evaluate a one-sided detector PSD on the canonical full frequency grid."""
    if detector_key not in DETECTOR_BY_KEY:
        raise ValueError(f"unknown detector: {detector_key!r}")
    if tdi not in {"sky-averaged", "effective"}:
        raise ValueError(
            "version 1 uses sky-averaged effective PSDs; TDI-channel PSDs are not applied"
        )
    spec = DETECTOR_BY_KEY[detector_key]
    arm = float(arm_length_m if arm_length_m is not None else (spec.arm_length_m or 2.5e9))
    acc = float(acc_noise_level if acc_noise_level is not None else (spec.acc_noise_level or 3.0e-15))
    oms = float(oms_noise_level if oms_noise_level is not None else (spec.oms_noise_level or 15.0e-12))
    if not all(np.isfinite([arm, acc, oms])) or arm <= 0.0 or acc <= 0.0 or oms <= 0.0:
        raise ValueError("arm length and noise levels must be positive and finite")

    from pycbc.psd import analytical_space as asp

    common = dict(
        length=grid.n_freq_full,
        delta_f=grid.delta_f_hz,
        low_freq_cutoff=grid.f_lower_hz,
    )
    # Version 1 uses the effective sky/polarization-averaged PSD, not a TDI
    # waveform response.  All three curves below are available offline:
    # the LISA SciRD curve, the analytical Taiji curve, and the TianQin fit.
    if detector_key == "lisa":
        series = asp.sensitivity_curve_lisa_scird(**common)
    elif detector_key == "taiji":
        series = asp.sensitivity_curve_taiji_analytical(
            **common, len_arm=arm, acc_noise_level=acc, oms_noise_level=oms
        )
    elif detector_key == "tianqin":
        series = asp.sensitivity_curve_tianqin_analytical(
            **common, len_arm=arm, acc_noise_level=acc, oms_noise_level=oms
        )
    else:
        series = asp.sensitivity_curve_taiji_analytical(
            **common, len_arm=arm, acc_noise_level=acc, oms_noise_level=oms
        )
    values = np.asarray(series.numpy(), dtype=float)
    if values.shape != (grid.n_freq_full,):
        raise ValueError("PyCBC returned a PSD with unexpected length")
    frequencies = grid.frequencies_hz()
    if not np.all(np.isfinite(values)):
        raise ValueError("detector PSD contains non-finite values")
    return PSDResult(
        detector=detector_key,
        label=spec.label,
        frequencies_hz=frequencies,
        psd=values,
        tdi="sky-averaged",
        source=spec.source,
        parameters={
            "arm_length_m": arm,
            "acc_noise_level": acc,
            "oms_noise_level": oms,
            "tdi_requested": tdi,
        },
        notes=(
            "One-sided sky/polarization-averaged effective PSD in strain^2/Hz. "
            "Source-frame PSD weighting only; no per-source antenna pattern, "
            "sky localisation, or TDI waveform response."
        ),
    )
