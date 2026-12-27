"""Point-mass gravitational lens in the wave-optics regime.

The exact expression follows Takahashi & Nakamura (2003), ApJ 611, 1044,
Eq. (17), with the Fourier convention conjugated for PyCBC/LALSuite.  PyCBC
maps a positive time delay ``+dt`` to a frequency-domain factor
``exp(-2*pi*i*f*dt)``; the conjugate convention is verified by a synthetic
two-image arrival-time test in the test suite.

Dimensionless frequency:
    w = 8*pi*G*M_Lz*f/c^3,   M_Lz = M_L (1 + z_L).

The complex amplification factor is ``F(w, y)`` and multiplies the unlensed
one-sided frequency-domain waveform.  The Kummer series is used where it is
numerically reliable; at high ``w`` the calibrated geometric-optics two-image
limit is used.  The diagnostics report exactly which branch was taken.
"""
from __future__ import annotations

import math
from dataclasses import dataclass

import numpy as np
from scipy.special import loggamma as _complex_loggamma

from ..utils.constants import MTSUN_S
from .base import LensModel, LensResponse

_SERIES_MAX_TERM = 1.0e10
_SERIES_ABORT_TERM = 1.0e14


def _finite(value: float) -> bool:
    return isinstance(value, (int, float)) and math.isfinite(float(value))


@dataclass(frozen=True)
class PointMassLensParameters:
    mass_lens_msun: float
    source_position_y: float
    z_lens: float = 0.0

    def as_dict(self) -> dict[str, float]:
        return {
            "mass_lens_msun": float(self.mass_lens_msun),
            "source_position_y": float(self.source_position_y),
            "z_lens": float(self.z_lens),
        }


@dataclass(frozen=True)
class PointMassLens(LensModel):
    """Point-mass lens model with wave-optics F(f)."""

    name: str = "point_mass"
    label: str = "点质量透镜"

    def validate(self, parameters: PointMassLensParameters) -> None:
        if not isinstance(parameters, PointMassLensParameters):
            raise TypeError("parameters must be PointMassLensParameters")
        if not _finite(parameters.mass_lens_msun) or parameters.mass_lens_msun <= 0.0:
            raise ValueError("lens mass must be positive and finite")
        if not _finite(parameters.source_position_y) or parameters.source_position_y < 0.0:
            raise ValueError("source_position_y must be finite and non-negative")
        if not _finite(parameters.z_lens) or parameters.z_lens < 0.0:
            raise ValueError("lens redshift z_lens must be finite and non-negative")

    def dimensionless_frequency_hz(
        self, frequencies_hz: np.ndarray, parameters: PointMassLensParameters
    ) -> np.ndarray:
        """w(f) = 8*pi*G*M_Lz*f/c^3."""
        self.validate(parameters)
        frequencies = np.asarray(frequencies_hz, dtype=float)
        return (
            8.0
            * np.pi
            * MTSUN_S
            * float(parameters.mass_lens_msun)
            * (1.0 + float(parameters.z_lens))
            * frequencies
        )

    @staticmethod
    def time_delay_seconds(parameters: PointMassLensParameters, y: float | None = None) -> float:
        """Time delay between the two geometric images, in seconds."""
        yy = float(parameters.source_position_y if y is None else y)
        if yy < 0.0:
            raise ValueError("source_position_y cannot be negative")
        r = math.sqrt(yy * yy + 4.0)
        tau = yy * r / 2.0 + math.log((r + yy) / (r - yy))
        return 4.0 * MTSUN_S * float(parameters.mass_lens_msun) * (1.0 + float(parameters.z_lens)) * tau

    def magnifications(self, parameters: PointMassLensParameters) -> tuple[float, float]:
        """Signed geometric image magnifications (mu_+, mu_-)."""
        self.validate(parameters)
        y = float(parameters.source_position_y)
        if y == 0.0:
            return math.inf, math.inf
        r = math.sqrt(y * y + 4.0)
        mu_plus = 0.5 + (y * y + 2.0) / (2.0 * y * r)
        mu_minus = 0.5 - (y * y + 2.0) / (2.0 * y * r)
        return mu_plus, mu_minus

    @staticmethod
    def _geometric_optics_old_convention(w: float, y: float) -> complex:
        """F_geo in the convention of the Takahashi/Nakamura reference form."""
        r = math.sqrt(y * y + 4.0)
        mu_plus = 0.5 + (y * y + 2.0) / (2.0 * y * r)
        mu_minus = 0.5 - (y * y + 2.0) / (2.0 * y * r)
        tau = y * r / 2.0 + math.log((r + y) / (r - y))
        return math.sqrt(abs(mu_plus)) - 1j * math.sqrt(abs(mu_minus)) * np.exp(1j * w * tau)

    @staticmethod
    def _geometric_optics_pycbc(w: float, y: float) -> complex:
        # Conjugation changes the relative image arrival-time phase from
        # exp(+i 2*pi*f*dt) to PyCBC's exp(-i 2*pi*f*dt).  The relative
        # amplitude and the Maslov phase are correspondingly conjugated.
        return complex(np.conj(PointMassLens._geometric_optics_old_convention(w, y)))

    @staticmethod
    def _prefactor_old_convention(w: float, y: float) -> complex:
        """exp(pi w / 4 + i w/2 (ln(w/2) - 2 phi_m)) Gamma(1 - i w/2)."""
        xm = (y + math.sqrt(y * y + 4.0)) / 2.0
        phi_m = (xm - y) ** 2 / 2.0 - math.log(xm)
        # Use log-gamma for the phase to avoid overflow in |Gamma| at large w.
        gamma_phase = float(np.imag(_complex_loggamma(1.0 - 1j * w / 2.0)))
        modulus = math.sqrt(math.pi * w / (-math.expm1(-math.pi * w)))
        phase = gamma_phase + (w / 2.0) * (math.log(w / 2.0) - 2.0 * phi_m)
        return modulus * np.exp(1j * phase)

    @staticmethod
    def _kummer_series(a: complex, z: complex) -> tuple[complex, float, bool]:
        """Kummer series for 1F1(a;1;z); returns (sum, max|term|, reliable)."""
        n_limit = int(6.0 * math.sqrt(abs(a * z)) + 200)
        term = 1.0 + 0.0j
        total = 1.0 + 0.0j
        largest = 1.0
        for n in range(1, n_limit + 1):
            term = term * (a + n - 1) * z / (n * n)
            total += term
            at = abs(term)
            if at > largest:
                largest = at
            if largest > _SERIES_ABORT_TERM:
                return total, largest, False
            if at < 1e-17 * largest and n > 20:
                break
        return total, largest, largest < _SERIES_MAX_TERM

    @classmethod
    def _amplification_scalar(cls, w: float, y: float) -> tuple[complex, str, float]:
        if w <= 0.0:
            return 1.0 + 0.0j, "unity", 0.0
        if y == 0.0:
            # 1F1(iw/2; 1; 0) = 1.  The exact axial expression remains valid
            # through the caustic, where the geometric image magnification
            # diverges.
            old = cls._prefactor_old_convention(w, 0.0)
            return complex(np.conj(old)), "axial", 0.0
        if w > 300.0:
            return cls._geometric_optics_pycbc(w, y), "geometric", math.inf
        a = 1j * w / 2.0
        z = 1j * w * y * y / 2.0
        series, largest, reliable = cls._kummer_series(a, z)
        if reliable:
            old = cls._prefactor_old_convention(w, y) * series
            return complex(np.conj(old)), "exact", largest
        return cls._geometric_optics_pycbc(w, y), "geometric", largest

    def amplification(
        self, frequencies_hz: np.ndarray, parameters: PointMassLensParameters
    ) -> LensResponse:
        self.validate(parameters)
        frequencies = np.asarray(frequencies_hz, dtype=float)
        if frequencies.ndim != 1 or frequencies.size == 0:
            raise ValueError("frequencies_hz must be a non-empty 1-D array")
        if not np.all(np.isfinite(frequencies)) or np.any(frequencies < 0.0):
            raise ValueError("frequencies_hz must be finite and non-negative")
        w_values = self.dimensionless_frequency_hz(frequencies, parameters)
        values = np.empty(frequencies.shape, dtype=np.complex128)
        methods: list[str] = []
        max_terms: list[float] = []
        for index, w in enumerate(w_values):
            value, method, largest = self._amplification_scalar(float(w), float(parameters.source_position_y))
            values[index] = value
            methods.append(method)
            max_terms.append(largest)
        counts = {name: methods.count(name) for name in sorted(set(methods))}
        diagnostics = {
            "model": self.name,
            "method_counts": counts,
            "geometric_fallback_frequencies_hz": [
                float(frequencies[i]) for i, method in enumerate(methods) if method == "geometric"
            ],
            "max_kummer_term": float(max(max_terms) if max_terms else 0.0),
            "series_max_term_limit": _SERIES_MAX_TERM,
            "note": (
                "Exact Kummer/axial branches are used where stable; high-w geometric branch "
                "is calibrated against the exact solution and records the fallback frequencies."
            ),
        }
        return LensResponse(frequencies_hz=frequencies, amplification=values, diagnostics=diagnostics)
