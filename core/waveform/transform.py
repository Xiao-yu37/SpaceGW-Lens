"""Public, convention-preserving time/frequency synthesis helpers."""
from __future__ import annotations

import numpy as np

from .models import WaveformGrid, WaveformUnavailableError


def synthesize_time_domain(
    hp_fd: np.ndarray,
    hc_fd: np.ndarray,
    grid: WaveformGrid,
    epoch_s: float,
) -> tuple[np.ndarray, np.ndarray]:
    """Inverse-transform band-limited polarizations with PyCBC conventions.

    ``hp_fd``/``hc_fd`` are the one-sided full FFT arrays (length
    ``grid.n_freq_full``).  The returned arrays have length ``grid.n_time`` and
    use PyCBC's native time origin; ``epoch_s`` labels the first sample.
    """
    from pycbc.types import FrequencySeries

    hp_array = np.asarray(hp_fd, dtype=np.complex128)
    hc_array = np.asarray(hc_fd, dtype=np.complex128)
    expected = (grid.n_freq_full,)
    if hp_array.shape != expected or hc_array.shape != expected:
        raise ValueError("frequency arrays do not match the canonical grid")
    try:
        hp_series = FrequencySeries(hp_array, delta_f=grid.delta_f_hz, epoch=float(epoch_s))
        hc_series = FrequencySeries(hc_array, delta_f=grid.delta_f_hz, epoch=float(epoch_s))
        hp_td = np.asarray(hp_series.to_timeseries(delta_t=grid.delta_t_s).numpy(), dtype=float)
        hc_td = np.asarray(hc_series.to_timeseries(delta_t=grid.delta_t_s).numpy(), dtype=float)
    except Exception as exc:
        raise WaveformUnavailableError(
            f"PyCBC time synthesis failed: {type(exc).__name__}: {exc}"
        ) from exc
    if hp_td.shape != (grid.n_time,) or hc_td.shape != (grid.n_time,):
        raise ValueError("time synthesis returned an unexpected length")
    if not np.all(np.isfinite(hp_td)) or not np.all(np.isfinite(hc_td)):
        raise ValueError("time synthesis returned non-finite samples")
    return hp_td, hc_td
