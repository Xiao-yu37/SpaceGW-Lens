from __future__ import annotations

import math

import numpy as np
import pytest

from core.analysis import snr_for_detector, snr_from_active_band
from core.detector import compute_detector_psd
from core.waveform import BinaryParameters, WaveformGrid, WaveformRequest, generate_waveform


def test_effective_psds_are_positive_and_ordered_at_one_millihz():
    grid = WaveformGrid(4.0e-4, 2.2e-3, 1.0 / 2.0**18, 2)
    mask = grid.active_mask()
    frequencies = grid.frequencies_hz()[mask]
    psds = {
        key: compute_detector_psd(key, grid).psd[mask]
        for key in ("lisa", "taiji", "tianqin")
    }
    for values in psds.values():
        assert np.all(values > 0.0)
        assert np.all(np.isfinite(values))
    at_1mhz = {
        key: float(np.interp(1.0e-3, frequencies, values)) for key, values in psds.items()
    }
    assert at_1mhz["lisa"] == pytest.approx(1.4e-38, rel=3e-1)
    # TianQin is not designed for the 1 mHz band and should be noisier here.
    assert at_1mhz["tianqin"] > at_1mhz["lisa"]
    assert at_1mhz["tianqin"] > at_1mhz["taiji"]


def test_snr_matches_manual_band_sum():
    hp = np.array([1.0 + 0.0j, 2.0 + 0.0j, 0.5j])
    hc = np.array([0.0j, 1.0 + 0.0j, 0.5 + 0.0j])
    psd = np.array([2.0, 4.0, 2.0])
    plus = snr_from_active_band(hp, hc, psd, delta_f_hz=0.25, mode="plus")
    both = snr_from_active_band(hp, hc, psd, delta_f_hz=0.25, mode="both")
    expected_plus = math.sqrt(4.0 * (1.0 / 2.0 + 4.0 / 4.0 + 0.25 / 2.0) * 0.25)
    expected_both = math.sqrt(
        4.0 * ((1.0 + 0.0) / 2.0 + (4.0 + 1.0) / 4.0 + (0.25 + 0.25) / 2.0) * 0.25
    )
    assert plus.snr == pytest.approx(expected_plus)
    assert both.snr == pytest.approx(expected_both)
    assert plus.frequency_count == 3
    assert both.mode == "both"


def test_lens_waveform_snr_can_be_computed_for_each_detector():
    grid = WaveformGrid(4.0e-4, 2.2e-3, 1.0 / 2.0**18, 2)
    params = BinaryParameters(1.0e6, 1.0e6, 6608.0, math.radians(60.0))
    waveform = generate_waveform(WaveformRequest("IMRPhenomD", params, grid))
    snrs = {key: snr_for_detector(waveform, key).snr for key in ("lisa", "taiji", "tianqin")}
    assert all(math.isfinite(value) and value > 0.0 for value in snrs.values())
    assert snrs["lisa"] > 1.0
    assert snrs["tianqin"] < snrs["lisa"]


def test_custom_detector_records_overrides():
    grid = WaveformGrid(4.0e-4, 2.2e-3, 1.0 / 2.0**18, 2)
    result = compute_detector_psd(
        "custom",
        grid,
        arm_length_m=1.0e9,
        acc_noise_level=1.0e-15,
        oms_noise_level=5.0e-12,
    )
    assert result.detector == "custom"
    assert result.parameters["arm_length_m"] == 1.0e9
    assert np.all(result.psd[grid.active_mask()] > 0.0)
