"""Singular isothermal sphere (SIS) lens in the wave-optics regime.

The exact diffraction integral is evaluated with the Matsunaga & Yamamoto
series as presented in Wu et al. (2025), arXiv:2508.17486, Eq. (16).  The
series is used for w <= 50 where wave-optics effects can be material.  At
higher w the calibrated geometric-optics two-image/single-image limit of the
same SIS model is used; the diagnostics identify every such frequency.

For PyCBC/LALSuite, a positive time delay multiplies the frequency-domain
waveform by exp(-2*pi*i*f*dt).  The reference Takahashi/Nakamura/Wu convention
uses the opposite sign, so the SIS amplification factor is returned conjugated
(equivalently, the time delay is +2*y*t_E for the second image).

SIS convention:
    theta_E = 4*pi*(sigma_v/c)^2 * D_LS/D_S
    t_E = (1+z_L) * (D_L D_S/(c D_LS)) * theta_E^2
    w = 2*pi*f*t_E
    y = beta/theta_E
    geometric: F = sqrt(mu_+) - i sqrt(|mu_-|) exp(2 i w y)  (y < 1)
               F = sqrt(mu_+)                              (y > 1)
"""
from __future__ import annotations

import math
from dataclasses import dataclass

import mpmath as mp
import numpy as np
from scipy.special import hyp1f1

from .base import LensModel, LensResponse

C_KMS = 299792.458
MPC_KM = 3.0856775814913673e19
_SIS_EXACT_W_LIMIT = 50.0
_SERIES_DOUBLE_TERM_LIMIT = 1.0e8


@dataclass(frozen=True)
class SISLensParameters:
    sigma_v_kms: float
    source_position_y: float
    z_lens: float = 0.0
    d_l_mpc: float = 1000.0
    d_s_mpc: float = 2000.0
    d_ls_mpc: float = 1000.0

    def as_dict(self) -> dict[str, float]:
        return {
            "sigma_v_kms": float(self.sigma_v_kms),
            "source_position_y": float(self.source_position_y),
            "z_lens": float(self.z_lens),
            "d_l_mpc": float(self.d_l_mpc),
            "d_s_mpc": float(self.d_s_mpc),
            "d_ls_mpc": float(self.d_ls_mpc),
        }


@dataclass(frozen=True)
class SISLens(LensModel):
    name: str = "sis"
    label: str = "奇异等温球透镜"

    def validate(self, parameters: SISLensParameters) -> None:
        if not isinstance(parameters, SISLensParameters):
            raise TypeError("parameters must be SISLensParameters")
        values = [
            parameters.sigma_v_kms,
            parameters.source_position_y,
            parameters.z_lens,
            parameters.d_l_mpc,
            parameters.d_s_mpc,
            parameters.d_ls_mpc,
        ]
        if not all(isinstance(value, (int, float)) and math.isfinite(float(value)) for value in values):
            raise ValueError("all SIS parameters must be finite numbers")
        if parameters.sigma_v_kms <= 0.0:
            raise ValueError("velocity dispersion sigma_v must be positive")
        if parameters.source_position_y <= 0.0:
            raise ValueError("source_position_y must be positive for the SIS model")
        if parameters.z_lens < 0.0:
            raise ValueError("lens redshift z_lens must be non-negative")
        if parameters.d_l_mpc <= 0.0 or parameters.d_s_mpc <= 0.0 or parameters.d_ls_mpc <= 0.0:
            raise ValueError("angular-diameter distances must be positive")
        if parameters.d_ls_mpc > parameters.d_s_mpc:
            raise ValueError("D_LS must not exceed D_S")

    def einstein_radius_rad(self, parameters: SISLensParameters) -> float:
        self.validate(parameters)
        sigma_ratio_sq = (parameters.sigma_v_kms / C_KMS) ** 2
        return 4.0 * math.pi * sigma_ratio_sq * (parameters.d_ls_mpc / parameters.d_s_mpc)

    def time_scale_seconds(self, parameters: SISLensParameters) -> float:
        """Einstein-radius time scale t_E in seconds."""
        theta_e = self.einstein_radius_rad(parameters)
        d_eff_seconds = (
            parameters.d_l_mpc * parameters.d_s_mpc / parameters.d_ls_mpc * MPC_KM / C_KMS
        )
        return (1.0 + parameters.z_lens) * d_eff_seconds * theta_e * theta_e

    def time_delay_seconds(self, parameters: SISLensParameters) -> float:
        self.validate(parameters)
        return 2.0 * parameters.source_position_y * self.time_scale_seconds(parameters)

    def magnifications(self, parameters: SISLensParameters) -> tuple[float, float]:
        """Signed magnifications of the outer/inner images.

        For y > 1 the SIS equation has a single image; the returned inner
        magnification is then zero and must not be interpreted as an image.
        """
        self.validate(parameters)
        y = parameters.source_position_y
        mu_plus = 1.0 + 1.0 / y
        if y < 1.0:
            mu_minus = 1.0 - 1.0 / y
        else:
            mu_minus = 0.0
        return mu_plus, mu_minus

    @staticmethod
    def _geometric_optics_old_convention(w: float, y: float) -> complex:
        mu_plus, mu_minus = SISLens._magnifications_scalar(y)
        if y < 1.0:
            return math.sqrt(abs(mu_plus)) - 1j * math.sqrt(abs(mu_minus)) * np.exp(2j * w * y)
        return math.sqrt(abs(mu_plus)) + 0.0j

    @staticmethod
    def _magnifications_scalar(y: float) -> tuple[float, float]:
        mu_plus = 1.0 + 1.0 / y
        mu_minus = 1.0 - 1.0 / y if y < 1.0 else 0.0
        return mu_plus, mu_minus

    @staticmethod
    def _geometric_optics_pycbc(w: float, y: float) -> complex:
        return complex(np.conj(SISLens._geometric_optics_old_convention(w, y)))

    @staticmethod
    def _series_double(w: float, y: float) -> tuple[complex | None, float]:
        """Evaluate the Matsunaga-Yamamoto series in double precision.

        Returns ``(value, max_term)``; ``value`` is ``None`` if cancellation is
        too large for reliable double-precision summation.
        """
        phi_m = -(y + 0.5)
        z = 1j * w * y * y / 2.0
        log_beta = math.log(2.0 * w) - 0.5j * math.pi
        total = 0.0 + 0.0j
        largest = 1.0
        converged = False
        for n in range(0, 501):
            log_coeff = math.lgamma(1.0 + n / 2.0) - math.lgamma(n + 1.0)
            term = (
                np.exp(log_coeff + 0.5 * n * log_beta)
                * complex(hyp1f1(-n / 2.0, 1.0, z))
            )
            total += term
            magnitude = abs(term)
            largest = max(largest, magnitude)
            if largest > _SERIES_DOUBLE_TERM_LIMIT:
                return None, largest
            if n > 30 and magnitude < 1e-16 * max(1.0, largest):
                converged = True
                break
        if not converged:
            return None, largest
        return complex(np.exp(-1j * w * phi_m) * total), largest

    @staticmethod
    def _series_mpmath(w: float, y: float) -> tuple[complex | None, float]:
        mp.mp.dps = 70
        phi_m = mp.mpf(-(y + 0.5))
        z = mp.mpc(0, 1) * w * y * y / 2.0
        total = mp.mpc(0)
        largest = mp.mpf(1)
        converged = False
        for n in range(0, 801):
            # Recompute the fractional power directly to avoid a base-branch
            # mismatch for odd n; the series is capped at 800 terms.
            power = mp.power(-mp.mpc(0, 1) * 2 * w, mp.mpf(n) / 2)
            term = (
                mp.gamma(1 + mp.mpf(n) / 2)
                / mp.factorial(n)
                * power
                * mp.hyp1f1(-mp.mpf(n) / 2, 1, z)
            )
            total += term
            magnitude = abs(term)
            if magnitude > largest:
                largest = magnitude
            threshold = max(mp.mpf(1), largest) * mp.mpf(10) ** (-mp.mp.dps + 12)
            if n > 30 and magnitude < threshold:
                converged = True
                break
        if not converged:
            return None, float(largest)
        return complex(mp.exp(-mp.mpc(0, 1) * w * phi_m) * total), float(largest)

    @classmethod
    def _amplification_scalar(cls, w: float, y: float, *, exact_w_limit: float = _SIS_EXACT_W_LIMIT) -> tuple[complex, str, float]:
        if w <= 0.0:
            return 1.0 + 0.0j, "unity", 0.0
        if w > exact_w_limit:
            return cls._geometric_optics_pycbc(w, y), "geometric", math.inf
        value, largest = cls._series_double(w, y)
        if value is not None:
            return complex(np.conj(value)), "exact_double", largest
        value, largest = cls._series_mpmath(w, y)
        if value is not None:
            return complex(np.conj(value)), "exact_mpmath", largest
        return cls._geometric_optics_pycbc(w, y), "geometric", largest

    def dimensionless_frequency_hz(
        self, frequencies_hz: np.ndarray, parameters: SISLensParameters
    ) -> np.ndarray:
        self.validate(parameters)
        return 2.0 * np.pi * self.time_scale_seconds(parameters) * np.asarray(frequencies_hz, dtype=float)

    def amplification(
        self, frequencies_hz: np.ndarray, parameters: SISLensParameters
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
        method_counts = {name: methods.count(name) for name in sorted(set(methods))}
        diagnostics = {
            "model": self.name,
            "method_counts": method_counts,
            "geometric_fallback_frequencies_hz": [
                float(frequencies[i]) for i, method in enumerate(methods) if method == "geometric"
            ],
            "max_series_term": float(max(max_terms) if max_terms else 0.0),
            "exact_w_limit": _SIS_EXACT_W_LIMIT,
            "theta_e_rad": self.einstein_radius_rad(parameters),
            "time_scale_seconds": self.time_scale_seconds(parameters),
            "note": (
                "SIS wave-optics series below w=50; high-w SIS geometric limit above it. "
                "Geometric fallback frequencies are recorded explicitly."
            ),
        }
        return LensResponse(frequencies_hz=frequencies, amplification=values, diagnostics=diagnostics)
