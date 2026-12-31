"""Public, convention-preserving time/frequency synthesis helpers."""
from __future__ import annotations

import numpy as np

from .models import WaveformGrid, WaveformUnavailableError


def centered_time_series(
    times_s: np.ndarray,
    hp_td: np.ndarray,
    hc_td: np.ndarray,
    *,
    merger_time_s: float = 0.0,
) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    """Return a display copy of a periodic time series centered on merger.

    PyCBC's native time arrays label the first FFT sample with a large negative
    epoch and end just before t=0.  For a frequency-domain IMR waveform the
    coalescence/ringdown therefore wraps around the cycle boundary.  This helper
    rolls that periodic series for display only; the stored result arrays and
    their native time convention are not modified.

    The merger sample is placed at index ``n // 2`` and assigned exactly
    ``merger_time_s``.  The returned window covers one full period, so it can
    be sliced around the merger without losing the post-merger ringdown.
    """
    times = np.asarray(times_s, dtype=float)
    hp = np.asarray(hp_td, dtype=float)
    hc = np.asarray(hc_td, dtype=float)
    if times.ndim != 1 or hp.shape != times.shape or hc.shape != times.shape:
        raise ValueError("time, hp and hc arrays must have the same one-dimensional shape")
    if times.size < 2:
        raise ValueError("at least two time samples are required")
    dt = float(times[1] - times[0])
    if not np.isfinite(dt) or dt <= 0.0:
        raise ValueError("time samples must be strictly increasing and finite")
    if not np.allclose(np.diff(times), dt, rtol=1e-9, atol=dt * 1e-9):
        raise ValueError("time samples must be uniformly spaced")
    n = times.size
    period = n * dt
    # The stored sample nearest to merger in the periodic representation.
    merger_index = int(np.round(((float(merger_time_s) - times[0]) % period) / dt)) % n
    center = n // 2
    shift = (center - merger_index) % n
    new_hp = np.roll(hp, shift)
    new_hc = np.roll(hc, shift)
    new_times = float(merger_time_s) + (np.arange(n, dtype=float) - center) * dt
    return new_times, new_hp, new_hc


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
