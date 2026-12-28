"""Point-mass gravitational lens in the wave-optics regime.

The governing expression is Takahashi & Nakamura (2003), ApJ 595, 1039,
Section 2.1, Eq. (17), evaluated as an analytic confluent-hypergeometric
(Kummer) expression.  No numerical diffraction integral is used.  The Fourier
convention is conjugated for PyCBC/LALSuite: PyCBC maps a positive time delay
``+dt`` to a frequency-domain factor ``exp(-2*pi*i*f*dt)``; the conjugate
convention is verified by a synthetic two-image arrival-time test.

Dimensionless frequency:
    w = 8*pi*G*M_Lz*f/c^3,   M_Lz = M_L (1 + z_L).

The complex amplification factor is ``F(w, y)`` and multiplies the unlensed
one-sided frequency-domain waveform.  The fast path keeps the current Gamma
function, Kummer series and y=0 axial solution.  If the double-precision
Kummer series is numerically unreliable, the exact Eq. (17) value is evaluated
with mpmath.  The geometric-optics expression, T&N Eq. (18), is only used as a
high-frequency limit when the Kummer series is unreliable *and* the
high-w/non-caustic engineering guard is satisfied.  The diagnostics report the
branch at every frequency.  The geometric branch is an asymptotic evaluation of
the same model, not an additional lens model.
"""
from __future__ import annotations

import math
from dataclasses import dataclass

import mpmath as mp
import numpy as np
from scipy.special import loggamma as _complex_loggamma

from ..utils.constants import MTSUN_S
from .base import LensModel, LensResponse

# Engineering numerical controls, not physical thresholds from T&N (2003).
_SERIES_MAX_TERM = 1.0e10
_SERIES_ABORT_TERM = 1.0e14
_GEOMETRIC_MIN_W = 300.0
_GEOMETRIC_MIN_W_Y2 = 1.0e3
_MPMATH_DPS = 80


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
        """Time delay between the two geometric images, in seconds.

        This is the T&N (2003) Eq. (18) point-mass delay, with the geometric
        mass converted to seconds by ``G M_sun / c^3``.  It is a diagnostic
        high-frequency quantity; the wave-optics calculation uses Eq. (17).
        """
        yy = float(parameters.source_position_y if y is None else y)
        if yy < 0.0:
            raise ValueError("source_position_y cannot be negative")
        r = math.sqrt(yy * yy + 4.0)
        tau = yy * r / 2.0 + math.log((r + yy) / (r - yy))
        return 4.0 * MTSUN_S * float(parameters.mass_lens_msun) * (1.0 + float(parameters.z_lens)) * tau

    def magnifications(self, parameters: PointMassLensParameters) -> tuple[float, float]:
        """Signed geometric image magnifications (mu_+, mu_-).

        T&N (2003), Eq. (18).  These are diagnostics and inputs to the
        high-frequency asymptotic limit, not the wave-optics solution.
        """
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
        """F_geo in the convention of the Takahashi/Nakamura reference form.

        T&N (2003), Eq. (18): the Eq. (17) high-frequency limit with the
        reference Fourier convention exp(+i w tau).  The public result below is
        conjugated for PyCBC.
        """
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
        """exp(pi w / 4 + i w/2 (ln(w/2) - 2 phi_m)) Gamma(1 - i w/2).

        T&N (2003) Eq. (17), before multiplication by the Kummer factor and
        before the PyCBC conjugation.
        """
        xm = (y + math.sqrt(y * y + 4.0)) / 2.0
        phi_m = (xm - y) ** 2 / 2.0 - math.log(xm)
        # Use log-gamma for the phase to avoid overflow in |Gamma| at large w.
        gamma_phase = float(np.imag(_complex_loggamma(1.0 - 1j * w / 2.0)))
        modulus = math.sqrt(math.pi * w / (-math.expm1(-math.pi * w)))
        phase = gamma_phase + (w / 2.0) * (math.log(w / 2.0) - 2.0 * phi_m)
        return modulus * np.exp(1j * phase)

    @staticmethod
    def mpmath_reference_amplification(w: float, y: float, dps: int = 80) -> complex:
        """Evaluate T&N (2003) Eq. (17) with mpmath as the accuracy baseline.

        This is intentionally a direct, transparent implementation of the
        analytic formula (Gamma function, exponential prefactor and Kummer
        function).  It uses the T&N Fourier convention and returns the
        PyCBC-conjugated value.  The same method is used as a high-precision
        fallback when the double-precision Kummer series is not reliable.
        """
        if not _finite(w) or not _finite(y) or w < 0.0 or y < 0.0:
            raise ValueError("w and y must be finite and non-negative")
        if w == 0.0:
            return 1.0 + 0.0j
        with mp.workdps(dps):
            ww = mp.mpf(w)
            yy = mp.mpf(y)
            i = mp.mpc(0, 1)
            xm = (yy + mp.sqrt(yy * yy + 4)) / 2
            phi_m = (xm - yy) ** 2 / 2 - mp.log(xm)
            prefactor = (
                mp.exp(mp.pi * ww / 4)
                * mp.gamma(1 - i * ww / 2)
                * mp.exp(i * ww / 2 * (mp.log(ww / 2) - 2 * phi_m))
            )
            reference = prefactor * mp.hyp1f1(i * ww / 2, 1, i * ww * yy * yy / 2)
            return complex(reference).conjugate()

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

    @staticmethod
    def _kummer_series_vector(
        a: np.ndarray, z: np.ndarray
    ) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
        """Vectorized Kummer series for an array of frequencies.

        The per-frequency n-limit and early-stop behavior mirror the scalar
        implementation.  Only the fallback points are then evaluated with the
        scalar/mpmath path.
        """
        a = np.asarray(a, dtype=np.complex128)
        z = np.asarray(z, dtype=np.complex128)
        n_limits = np.asarray(6.0 * np.sqrt(np.abs(a * z)) + 200, dtype=int)
        term = np.ones(a.shape, dtype=np.complex128)
        total = np.ones(a.shape, dtype=np.complex128)
        largest = np.ones(a.shape, dtype=float)
        active = np.ones(a.shape, dtype=bool)
        for n in range(1, int(n_limits.max()) + 1):
            use = active & (n <= n_limits)
            if not np.any(use):
                break
            term[use] *= (a[use] + n - 1) * z[use] / (n * n)
            total[use] += term[use]
            at = np.abs(term)
            largest[use] = np.maximum(largest[use], at[use])
            active[use & (largest > _SERIES_ABORT_TERM)] = False
            active[use & (at < 1e-17 * largest) & (n > 20)] = False
        return total, largest, largest < _SERIES_MAX_TERM

    @staticmethod
    def _prefactor_old_convention_vector(w: np.ndarray, y: float) -> np.ndarray:
        """Vectorized gamma/exponential prefactor of T&N Eq. (17)."""
        w = np.asarray(w, dtype=float)
        xm = (y + math.sqrt(y * y + 4.0)) / 2.0
        phi_m = (xm - y) ** 2 / 2.0 - math.log(xm)
        gamma_phase = np.imag(_complex_loggamma(1.0 - 1j * w / 2.0))
        modulus = np.sqrt(np.pi * w / (-np.expm1(-np.pi * w)))
        phase = gamma_phase + (w / 2.0) * (np.log(w / 2.0) - 2.0 * phi_m)
        return modulus * np.exp(1j * phase)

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

        # Fast exact path: Gamma/Kummer series.  The exact Eq. (17) expression
        # is preferred whenever the series has retained enough digits.
        a = 1j * w / 2.0
        z = 1j * w * y * y / 2.0
        series, largest, reliable = cls._kummer_series(a, z)
        if reliable:
            old = cls._prefactor_old_convention(w, y) * series
            return complex(np.conj(old)), "exact", largest

        # Only after the exact series is numerically unreliable do we invoke
        # the high-frequency geometric limit.  The w*y^2 guard excludes the
        # caustic neighbourhood where the geometric amplitude diverges.
        if w > _GEOMETRIC_MIN_W and w * y * y > _GEOMETRIC_MIN_W_Y2:
            return cls._geometric_optics_pycbc(w, y), "geometric", largest

        # Numerically difficult but not in the validated geometric regime:
        # evaluate the same Eq. (17) with high precision.
        return (
            cls.mpmath_reference_amplification(w, y, dps=_MPMATH_DPS),
            "mpmath",
            largest,
        )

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
        y = float(parameters.source_position_y)
        values = np.empty(frequencies.shape, dtype=np.complex128)
        methods = ["unity"] * frequencies.size
        max_terms = np.zeros(frequencies.shape, dtype=float)
        positive = w_values > 0.0
        if y == 0.0 and np.any(positive):
            w = w_values[positive]
            values[positive] = np.conj(self._prefactor_old_convention_vector(w, 0.0))
            methods = [
                "axial" if flag else name
                for flag, name in zip(positive.tolist(), methods)
            ]
        elif np.any(positive):
            a = 1j * w_values / 2.0
            z = 1j * w_values * y * y / 2.0
            total, largest, reliable = self._kummer_series_vector(a, z)
            exact = positive & reliable
            if np.any(exact):
                values[exact] = np.conj(
                    self._prefactor_old_convention_vector(w_values[exact], y) * total[exact]
                )
                max_terms[exact] = largest[exact]
                methods = [
                    "exact" if flag else name
                    for flag, name in zip(exact.tolist(), methods)
                ]
            for index in np.flatnonzero(positive & ~reliable):
                value, method, largest = self._amplification_scalar(
                    float(w_values[index]), y
                )
                values[index] = value
                methods[index] = method
                max_terms[index] = largest
        if np.any(~positive):
            values[~positive] = 1.0 + 0.0j
        counts = {name: methods.count(name) for name in sorted(set(methods))}
        diagnostics = {
            "model": self.name,
            "method_counts": counts,
            "geometric_fallback_frequencies_hz": [
                float(frequencies[i]) for i, method in enumerate(methods) if method == "geometric"
            ],
            "mpmath_fallback_frequencies_hz": [
                float(frequencies[i]) for i, method in enumerate(methods) if method == "mpmath"
            ],
            "max_kummer_term": float(np.max(max_terms)) if max_terms.size else 0.0,
            "series_max_term_limit": _SERIES_MAX_TERM,
            "geometric_min_w": _GEOMETRIC_MIN_W,
            "geometric_min_w_y2": _GEOMETRIC_MIN_W_Y2,
            "mpmath_dps": _MPMATH_DPS,
            "branch_rule": (
                "Kummer exact if series reliable; geometric T&N Eq. (18) only if series "
                "unreliable and w > geometric_min_w and w*y^2 > geometric_min_w_y2; "
                "otherwise high-precision mpmath evaluation of T&N Eq. (17)."
            ),
            "note": (
                "The wave-optics result follows T&N (2003) Eq. (17). The geometric branch is "
                "the Eq. (18) high-frequency limit. Thresholds are engineering parameters, "
                "not physical thresholds stated by T&N."
            ),
        }
        return LensResponse(frequencies_hz=frequencies, amplification=values, diagnostics=diagnostics)
