"""One-click, real-computation demo pipeline used by the home page."""
from __future__ import annotations

import math
from functools import lru_cache

from core.analysis import snr_from_active_band
from core.detector import compute_detector_psd
from core.lens import (
    PointMassLens,
    PointMassLensParameters,
    SISLens,
    SISLensParameters,
)
from core.waveform import BinaryParameters, WaveformGrid, WaveformRequest, generate_waveform


@lru_cache(maxsize=1)
def _demo_source():
    grid = WaveformGrid(4.0e-4, 2.2e-3, 1.0 / 2.0**18, 2)
    source = generate_waveform(
        WaveformRequest(
            "IMRPhenomD",
            BinaryParameters(3.0e4, 3.0e4, 6608.0, math.radians(60.0)),
            grid,
            max_nyquist_factor=16,
        )
    )
    return source


def _demo_snr(source, lensed):
    grid = source.grid
    psd_result = compute_detector_psd("lisa", grid)
    frequencies, hp_l, hc_l = lensed.active_band()
    _frequencies, hp_u, hc_u = lensed.unlensed.active_band()
    psd_active = psd_result.psd[lensed.band_mask]
    lensed_snr = snr_from_active_band(
        hp_l,
        hc_l,
        psd_active,
        delta_f_hz=grid.delta_f_hz,
        frequencies_hz=frequencies,
        detector="lisa",
        detector_label=psd_result.label,
        tdi=psd_result.tdi,
        mode="plus",
        psd_source=psd_result.source,
    )
    unlensed_snr = snr_from_active_band(
        hp_u,
        hc_u,
        psd_active,
        delta_f_hz=grid.delta_f_hz,
        frequencies_hz=frequencies,
        detector="lisa",
        detector_label=psd_result.label,
        tdi=psd_result.tdi,
        mode="plus",
        psd_source=psd_result.source,
    )
    return {
        "source": source,
        "lensed": lensed,
        "psd_result": psd_result,
        "lensed_snr": lensed_snr,
        "unlensed_snr": unlensed_snr,
    }


def run_point_mass_demo() -> dict:
    """Generate IMRPhenomD -> point-mass lens -> LISA PSD-weighted SNR."""
    source = _demo_source()
    lensed = PointMassLens().apply(
        source,
        PointMassLensParameters(mass_lens_msun=1.0e8, source_position_y=1.0, z_lens=0.0),
    )
    return _demo_snr(source, lensed)


def run_sis_demo() -> dict:
    """Generate the wave-optics SIS low-delay example and its LISA SNR."""
    source = _demo_source()
    lensed = SISLens().apply(
        source,
        SISLensParameters(
            sigma_v_kms=20.0,
            source_position_y=0.5,
            z_lens=0.0,
            d_l_mpc=1000.0,
            d_s_mpc=2000.0,
            d_ls_mpc=1000.0,
        ),
    )
    return _demo_snr(source, lensed)
