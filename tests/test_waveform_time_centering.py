"""Regression tests for the waveform display-time centering helper."""
from __future__ import annotations

import numpy as np
import pytest

from core.waveform.transform import centered_time_series


def test_centered_time_series_places_periodic_merger_at_zero():
    n = 8
    times = -np.arange(n, 0, -1, dtype=float)  # -8, -7, ..., -1
    hp = np.arange(n, dtype=float)
    hc = -hp
    new_times, new_hp, new_hc = centered_time_series(times, hp, hc, merger_time_s=0.0)
    center = n // 2
    assert new_times[center] == pytest.approx(0.0)
    assert new_hp[center] == pytest.approx(hp[0])
    assert new_hc[center] == pytest.approx(hc[0])
    assert np.allclose(new_hp, np.roll(hp, center))
    assert np.allclose(new_hc, np.roll(hc, center))
    assert new_times.size == n
    assert np.all(np.diff(new_times) > 0.0)


def test_centered_time_series_rejects_non_uniform_time_axis():
    times = np.array([-2.0, -1.0, 1.0, 2.0])
    with pytest.raises(ValueError, match="uniform"):
        centered_time_series(times, np.zeros(4), np.zeros(4))
