from __future__ import annotations

import math

import numpy as np
import pytest

from core.lens import PointMassLens, PointMassLensParameters
from core.waveform import (
    BinaryParameters,
    WaveformGrid,
    WaveformRequest,
    WaveformResult,
    generate_waveform,
)
from core.waveform.transform import synthesize_time_domain


def test_point_mass_low_frequency_limit_and_time_delay():
    lens = PointMassLens()
    params = PointMassLensParameters(mass_lens_msun=100.0, source_position_y=1.0)
    lens.validate(params)
    f_low = np.array([1e-8, 1e-7])
    response = lens.amplification(f_low, params)
    assert np.allclose(response.amplification, 1.0, atol=1e-4)
    assert response.amplitude.shape == f_low.shape
    assert np.all(np.isfinite(response.amplitude))
    delay = lens.time_delay_seconds(params)
    assert delay == pytest.approx(4.10e-3, rel=2e-3)
    mu_plus, mu_minus = lens.magnifications(params)
    assert mu_plus > 0.0 and mu_minus < 0.0
    assert mu_plus + mu_minus == pytest.approx(1.0, rel=1e-12)


@pytest.mark.parametrize(
    "w,y,expected_method,max_error",
    [
        (1.0, 1.0, "exact", 1e-9),
        (10.0, 1.0, "exact", 1e-9),
        (30.0, 1.0, "mpmath", 1e-12),
        (100.0, 0.3, "mpmath", 1e-12),
        (500.0, 0.03, "exact", 1e-6),
        (1000.0, 0.01, "exact", 1e-6),
        (300.0, 0.3, "mpmath", 1e-12),
        (1000.0, 0.1, "mpmath", 1e-12),
        (3000.0, 0.03, "mpmath", 1e-12),
        (3000.0, 0.1, "mpmath", 1e-12),
        (1000.0, 1.0, "mpmath", 1e-12),
        (1000.0, 1.1, "geometric", 5e-4),
        (3000.0, 0.6, "geometric", 1e-4),
        (3000.0, 1.0, "geometric", 1e-5),
    ],
)
def test_point_mass_analytic_branches_match_mpmath(w, y, expected_method, max_error):
    """Compare every branch against the 80-digit Eq. (17) reference.

    The high-w, small-y cases at the top of this table are the regression
    guard for the old ``w > 300 -> geometric`` shortcut.
    """
    lens = PointMassLens()
    value, method, _largest = lens._amplification_scalar(w, y)
    assert method == expected_method
    if method == "geometric":
        assert w > 300.0
        assert w * y * y > 1000.0
    reference = lens.mpmath_reference_amplification(w, y, dps=80)
    assert abs(reference) > 0.0
    assert abs(value - reference) / abs(reference) < max_error


@pytest.mark.parametrize(
    "w,y,expected_method",
    [
        (500.0, 0.03, "exact"),
        (1000.0, 0.01, "exact"),
        (1000.0, 0.1, "mpmath"),
        (3000.0, 0.03, "mpmath"),
        (3000.0, 0.1, "mpmath"),
    ],
)
def test_point_mass_high_w_small_y_never_uses_geometric(w, y, expected_method):
    """High w with small y stays on Eq. (17), not the geometric limit."""
    lens = PointMassLens()
    value, method, _largest = lens._amplification_scalar(w, y)
    assert method == expected_method
    assert method != "geometric"
    reference = lens.mpmath_reference_amplification(w, y, dps=80)
    assert abs(value - reference) / abs(reference) < 1e-6


def test_point_mass_geometric_branch_is_guarded_and_reported():
    lens = PointMassLens()
    value, method, largest = lens._amplification_scalar(3000.0, 1.0)
    assert method == "geometric"
    assert math.isfinite(largest)
    reference = lens.mpmath_reference_amplification(3000.0, 1.0, dps=80)
    assert abs(value - reference) / abs(reference) < 1e-5
    params = PointMassLensParameters(mass_lens_msun=1.0e10, source_position_y=1.0)
    freqs = np.linspace(4.0e-4, 2.2e-3, 30)
    response = lens.amplification(freqs, params)
    assert "method_counts" in response.diagnostics
    assert sum(response.diagnostics["method_counts"].values()) == freqs.size
    assert response.diagnostics["geometric_min_w"] > 0.0
    assert response.diagnostics["geometric_min_w_y2"] > 0.0
    assert "mpmath_fallback_frequencies_hz" in response.diagnostics
    assert "geometric_fallback_frequencies_hz" in response.diagnostics


def test_point_mass_axial_solution_is_finite():
    lens = PointMassLens()
    value, method, _largest = lens._amplification_scalar(10.0, 0.0)
    assert method == "axial"
    assert math.isfinite(abs(value))
    reference = lens.mpmath_reference_amplification(10.0, 0.0, dps=80)
    assert abs(value - reference) / abs(reference) < 1e-12
    params = PointMassLensParameters(mass_lens_msun=1.0e8, source_position_y=0.0)
    response = lens.amplification(np.array([4.0e-4, 1.0e-3]), params)
    assert np.all(np.isfinite(response.amplification))


def _synthetic_pulse_result() -> tuple[WaveformResult, WaveformGrid]:
    # A broadband, short Gaussian-modulated source in the band 20-80 Hz.  The
    # linear phase places the unlensed pulse at t=0.2 s.
    grid = WaveformGrid(20.0, 80.0, 1.0, nyquist_factor=2)
    frequencies = grid.frequencies_hz()
    active = grid.active_mask()
    center_frequency = 50.0
    bandwidth = 12.0
    t_center = 0.2
    amplitudes = np.zeros(frequencies.shape, dtype=float)
    amplitudes[active] = np.exp(-0.5 * ((frequencies[active] - center_frequency) / bandwidth) ** 2)
    amplitudes *= (frequencies > 20.0) & (frequencies < 80.0)
    hp_fd = amplitudes * np.exp(-1j * 2.0 * np.pi * frequencies * t_center)
    hc_fd = np.zeros_like(hp_fd)
    hp_td, hc_td = synthesize_time_domain(hp_fd, hc_fd, grid, 0.0)
    times = np.arange(grid.n_time, dtype=float) * grid.delta_t_s
    result = WaveformResult(
        template="SyntheticPulse",
        category="test",
        native_domain="fd",
        parameters=BinaryParameters(30.0, 25.0, 1000.0, math.pi / 3.0),
        requested_grid=grid,
        grid=grid,
        frequencies_hz=frequencies,
        hp_fd=hp_fd.astype(complex),
        hc_fd=hc_fd.astype(complex),
        times_s=times,
        hp_td=hp_td,
        hc_td=hc_td,
        band_mask=active,
        metadata={"time_epoch_s": 0.0},
    )
    return result, grid


def test_point_mass_second_image_arrives_after_primary():
    waveform, grid = _synthetic_pulse_result()
    lens = PointMassLens()
    params = PointMassLensParameters(mass_lens_msun=1.0e4, source_position_y=1.0)
    lensed = lens.apply(waveform, params)
    times = lensed.times_s
    unlensed_peak = times[int(np.argmax(np.abs(waveform.hp_td)))]
    delay = lens.time_delay_seconds(params)
    # The synthetic pulse is centred at 0.2 s; the delayed image should appear
    # one geometric time delay later.  Use an envelope peak to avoid carrier
    # phase oscillations dominating a raw maximum.
    from scipy.signal import hilbert

    envelope = np.abs(hilbert(lensed.hp_td))
    expected = unlensed_peak + delay
    mask = (times > expected - 0.05) & (times < expected + 0.05)
    assert np.any(mask)
    delayed_peak = times[mask][int(np.argmax(envelope[mask]))]
    assert abs(delayed_peak - expected) < 0.015
    assert lensed.hp_fd.shape == waveform.hp_fd.shape
    assert lensed.hp_td.shape == waveform.hp_td.shape
    assert "method_counts" in lensed.diagnostics
    assert np.any(np.abs(lensed.hp_fd) > 0.0)
    assert grid.n_time == len(times)
