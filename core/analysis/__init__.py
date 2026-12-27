"""Signal-analysis services."""
from .snr import SnrResult, snr_for_detector, snr_from_active_band

__all__ = ["SnrResult", "snr_for_detector", "snr_from_active_band"]
