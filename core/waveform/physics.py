"""Small, documented waveform-physics estimates used for validation and plotting."""
from __future__ import annotations

import math

from ..utils.constants import MTSUN_S


def f_isco_hz(total_mass_msun: float) -> float:
    """Nonspinning test-particle ISCO frequency estimate."""
    if total_mass_msun <= 0.0:
        raise ValueError("total_mass_msun must be positive")
    return 1.0 / (6.0**1.5 * math.pi * MTSUN_S * total_mass_msun)


def newtonian_time_to_merger_s(chirp_mass_msun: float, f_lower_hz: float) -> float:
    """Newtonian quadrupole estimate of the time from f_lower to coalescence.

    This is only a scale estimate used for display windows and sanity checks, not
    a replacement for a PN/EOB inspiral time.
    """
    if chirp_mass_msun <= 0.0 or f_lower_hz <= 0.0:
        raise ValueError("chirp_mass_msun and f_lower_hz must be positive")
    chirp_time = MTSUN_S * chirp_mass_msun
    return (5.0 / 256.0) * (math.pi * f_lower_hz) ** (-8.0 / 3.0) * chirp_time ** (-5.0 / 3.0)
