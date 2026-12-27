from __future__ import annotations

import io
import json
import math
from dataclasses import replace

import numpy as np
import pytest

from core.experiments import RunStore
from core.waveform import (
    BinaryParameters,
    WaveformGenerationError,
    WaveformGrid,
    WaveformRequest,
    WaveformResult,
    WaveformValidationError,
    common_active_frequencies,
    compare_templates,
    comparison_metrics,
    f_isco_hz,
    generate_waveform,
    newtonian_time_to_merger_s,
    phase_alignment,
    save_waveform_run,
    validate_request,
    waveform_to_npz_bytes,
)
from core.waveform.catalog import TEMPLATES_BY_NAME

STELLAR_GRID = WaveformGrid(f_lower_hz=20.0, f_final_hz=512.0, delta_f_hz=0.25, nyquist_factor=2)
LISA_GRID = WaveformGrid(
    f_lower_hz=4.0e-4, f_final_hz=2.2e-3, delta_f_hz=1.0 / 2**18, nyquist_factor=2
)
STELLAR_PARAMS = BinaryParameters(
    mass1_msun=30.0,
    mass2_msun=25.0,
    distance_mpc=1000.0,
    inclination_rad=math.pi / 3.0,
    coa_phase_rad=0.0,
)
AVAILABLE_TEMPLATES = [
    "TaylorF2",
    "TaylorT4",
    "SpinTaylorT4",
    "IMRPhenomD",
    "IMRPhenomXAS",
    "IMRPhenomPv2",
    "SEOBNRv4",
]


def test_grid_geometry_stellar():
    assert STELLAR_GRID.n_band == 2048
    assert STELLAR_GRID.n_time == 8192
    assert STELLAR_GRID.n_freq_full == 4097
    assert STELLAR_GRID.f_nyquist_hz == 1024.0
    assert math.isclose(STELLAR_GRID.delta_t_s, 1.0 / 2048.0)
    assert STELLAR_GRID.active_mask().sum() == 1969
    frequencies = STELLAR_GRID.frequencies_hz()
    assert frequencies.shape == (4097,)
    assert frequencies[-1] == 1024.0


def test_grid_geometry_lisa():
    assert LISA_GRID.n_band == 576
    assert LISA_GRID.n_time == 2304
    assert LISA_GRID.n_freq_full == 1153
    assert math.isclose(LISA_GRID.f_nyquist_hz, 0.00439453125)
    assert math.isclose(LISA_GRID.delta_t_s, 262144.0 / 2304.0)
    assert LISA_GRID.active_mask().sum() == 472
    assert LISA_GRID.f_active_max_hz <= LISA_GRID.f_final_hz


@pytest.mark.parametrize(
    "kwargs",
    [
        dict(f_lower_hz=0.0, f_final_hz=100.0, delta_f_hz=1.0),
        dict(f_lower_hz=20.0, f_final_hz=10.0, delta_f_hz=1.0),
        dict(f_lower_hz=20.0, f_final_hz=100.0, delta_f_hz=0.0),
        dict(f_lower_hz=20.0, f_final_hz=100.0, delta_f_hz=1.0, nyquist_factor=1),
        dict(f_lower_hz=200.0, f_final_hz=100.0, delta_f_hz=1.0),
        dict(f_lower_hz=20.0, f_final_hz=50.0, delta_f_hz=100.0),
    ],
)
def test_invalid_grids_are_rejected(kwargs):
    with pytest.raises(ValueError):
        WaveformGrid(**kwargs)


def test_template_unknown_and_spin_validation():
    unknown = WaveformRequest("NotATemplate", STELLAR_PARAMS, STELLAR_GRID)
    with pytest.raises(WaveformValidationError):
        validate_request(unknown)

    spin_taylor_t4 = BinaryParameters(
        mass1_msun=30.0,
        mass2_msun=25.0,
        distance_mpc=1000.0,
        inclination_rad=math.pi / 3.0,
        spin1z=0.05,
    )
    request = WaveformRequest("TaylorT4", spin_taylor_t4, STELLAR_GRID)
    with pytest.raises(WaveformValidationError, match="non-spinning"):
        validate_request(request)

    aligned_x = BinaryParameters(
        mass1_msun=30.0,
        mass2_msun=25.0,
        distance_mpc=1000.0,
        inclination_rad=math.pi / 3.0,
        spin1x=0.1,
    )
    with pytest.raises(WaveformValidationError, match="aligned"):
        validate_request(WaveformRequest("IMRPhenomD", aligned_x, STELLAR_GRID))
    with pytest.raises(WaveformValidationError, match="aligned"):
        validate_request(WaveformRequest("TaylorF2", aligned_x, STELLAR_GRID))

    too_large = BinaryParameters(
        mass1_msun=30.0,
        mass2_msun=25.0,
        distance_mpc=1000.0,
        inclination_rad=math.pi / 3.0,
        spin1x=0.8,
        spin1y=0.8,
    )
    with pytest.raises(WaveformValidationError, match="spin magnitudes"):
        validate_request(WaveformRequest("SpinTaylorT4", too_large, STELLAR_GRID))

    valid_precessing = BinaryParameters(
        mass1_msun=30.0,
        mass2_msun=25.0,
        distance_mpc=1000.0,
        inclination_rad=math.pi / 3.0,
        spin1x=0.3,
        spin1y=0.2,
        spin1z=0.1,
    )
    template = validate_request(WaveformRequest("SpinTaylorT4", valid_precessing, STELLAR_GRID))
    assert template.name == "SpinTaylorT4"
    assert template.supports_precession


@pytest.mark.parametrize(
    "field,value",
    [
        ("mass1_msun", 0.0),
        ("mass2_msun", -1.0),
        ("distance_mpc", 0.0),
        ("inclination_rad", math.pi + 0.1),
    ],
)
def test_invalid_binary_parameters_are_rejected(field, value):
    values = dict(
        mass1_msun=30.0,
        mass2_msun=25.0,
        distance_mpc=1000.0,
        inclination_rad=math.pi / 3.0,
    )
    values[field] = value
    request = WaveformRequest("TaylorF2", BinaryParameters(**values), STELLAR_GRID)
    with pytest.raises(WaveformValidationError):
        validate_request(request)


@pytest.mark.parametrize("template_name", AVAILABLE_TEMPLATES)
def test_all_available_templates_generate_real_waveforms(template_name):
    request = WaveformRequest(template_name, STELLAR_PARAMS, STELLAR_GRID)
    result = generate_waveform(request)

    assert isinstance(result, WaveformResult)
    assert result.template == template_name
    assert result.native_domain == ("fd" if TEMPLATES_BY_NAME[template_name].uses_fd else "td")
    assert result.frequencies_hz.shape == (STELLAR_GRID.n_freq_full,)
    assert result.hp_fd.shape == (STELLAR_GRID.n_freq_full,)
    assert result.hc_fd.shape == (STELLAR_GRID.n_freq_full,)
    assert result.times_s.shape == (STELLAR_GRID.n_time,)
    assert result.hp_td.shape == (STELLAR_GRID.n_time,)
    assert result.hc_td.shape == (STELLAR_GRID.n_time,)
    assert np.all(np.isfinite(result.hp_fd))
    assert np.all(np.isfinite(result.hc_fd))
    assert np.all(np.isfinite(result.hp_td))
    assert np.all(np.isfinite(result.hc_td))
    assert np.all(result.hp_fd[~result.band_mask] == 0.0)
    assert np.any(np.abs(result.hp_fd[result.band_mask]) > 0.0)

    active_f, active_hp, active_hc = result.active_band()
    assert active_f.shape == active_hp.shape == active_hc.shape
    assert np.all(active_f >= STELLAR_GRID.f_lower_hz)
    assert np.all(active_f <= STELLAR_GRID.f_final_hz)
    assert math.isclose(result.grid.delta_t_s, STELLAR_GRID.delta_t_s)
    assert result.generation_seconds > 0.0
    assert result.metadata["conversion"]


def test_waveform_derived_quantities_match_grid_and_physics():
    from core.waveform.derived import derived_quantities

    params = BinaryParameters(
        mass1_msun=1.0e6,
        mass2_msun=1.0e6,
        distance_mpc=6608.0,
        inclination_rad=math.pi / 3.0,
    )
    result = generate_waveform(WaveformRequest("IMRPhenomD", params, LISA_GRID))
    derived = derived_quantities(result)
    assert derived["total_mass_msun"] == pytest.approx(2.0e6)
    assert derived["symmetric_mass_ratio"] == pytest.approx(0.25)
    assert derived["chirp_mass_msun"] == pytest.approx(2.0e6 * 0.25**0.6)
    assert derived["f_isco_hz"] == pytest.approx(f_isco_hz(2.0e6), rel=1e-6)
    assert derived["fft_duration_s"] == pytest.approx(LISA_GRID.duration_s)
    assert derived["active_bins"] == 472
    assert derived["phase_cycles_in_band"] is not None
    assert derived["phase_cycles_in_band"] > 0.0
    assert "f_ISCO" in derived["stage_hint"]
    assert "z=0" in derived["source_frame_note"]


def test_generation_metadata_is_json_serialisable():
    result = generate_waveform(WaveformRequest("TaylorF2", STELLAR_PARAMS, STELLAR_GRID))
    encoded = json.dumps(result.metadata, ensure_ascii=False)
    assert "effective_grid" in encoded
    assert "time_origin_note" in encoded


def test_taylor_f2_beyond_isco_is_warned():
    result = generate_waveform(WaveformRequest("TaylorF2", STELLAR_PARAMS, STELLAR_GRID))
    assert any("ISCO" in warning for warning in result.warnings)


def test_precessing_models_accept_three_dimensional_spins():
    params = BinaryParameters(
        mass1_msun=30.0,
        mass2_msun=25.0,
        distance_mpc=1000.0,
        inclination_rad=math.pi / 3.0,
        spin1x=0.2,
        spin1y=0.1,
        spin1z=0.1,
        spin2x=-0.1,
        spin2y=0.05,
        spin2z=0.0,
    )
    for name in ("SpinTaylorT4", "IMRPhenomPv2"):
        result = generate_waveform(WaveformRequest(name, params, STELLAR_GRID))
        assert result.template == name
        assert np.any(np.abs(result.hp_fd[result.band_mask]) > 0.0)


def test_lisa_active_band_is_common_across_native_domains():
    params = BinaryParameters(
        mass1_msun=1.0e6,
        mass2_msun=1.0e6,
        distance_mpc=6608.0,
        inclination_rad=math.pi / 3.0,
    )
    results = [
        generate_waveform(WaveformRequest(name, params, LISA_GRID))
        for name in ("TaylorF2", "IMRPhenomD", "TaylorT4")
    ]
    for result in results:
        assert result.active_band()[0].shape == (472,)
    for result in results[1:]:
        assert np.array_equal(result.active_band()[0], results[0].active_band()[0])


@pytest.mark.slow
def test_seobnrv4_lisa_uses_adaptive_nyquist_sampling():
    params = BinaryParameters(
        mass1_msun=1.0e6,
        mass2_msun=1.0e6,
        distance_mpc=6608.0,
        inclination_rad=math.pi / 3.0,
    )
    result = generate_waveform(WaveformRequest("SEOBNRv4", params, LISA_GRID))
    assert result.grid.nyquist_factor > LISA_GRID.nyquist_factor
    assert result.metadata["adaptive_sampling"]["retries"]
    assert result.active_band()[0].shape == (472,)
    assert any("Adaptive sampling" in warning for warning in result.warnings)


def test_seobnrv4_rom_data_dependence():
    """The ROM is usable when the official data file is present, otherwise it must fail loudly."""
    if TEMPLATES_BY_NAME["SEOBNRv4_ROM"].status == "blocked_missing_data":
        with pytest.raises(WaveformGenerationError) as error:
            generate_waveform(WaveformRequest("SEOBNRv4_ROM", STELLAR_PARAMS, STELLAR_GRID))
        message = str(error.value)
        assert "SEOBNRv4_ROM" in message
        assert "hdf5" in message
    else:
        result = generate_waveform(WaveformRequest("SEOBNRv4_ROM", STELLAR_PARAMS, STELLAR_GRID))
        assert result.active_sample_count > 0
        assert result.native_domain == "fd"


def test_physics_scale_estimates_are_sane():
    assert 78.0 < f_isco_hz(55.0) < 81.0
    assert newtonian_time_to_merger_s(23.8, 20.0) > 0.0
    with pytest.raises(ValueError):
        f_isco_hz(0.0)
    with pytest.raises(ValueError):
        newtonian_time_to_merger_s(0.0, 20.0)


def test_npz_export_contains_arrays_and_metadata():
    result = generate_waveform(WaveformRequest("TaylorF2", STELLAR_PARAMS, STELLAR_GRID))
    payload = waveform_to_npz_bytes(result)
    archive = np.load(io.BytesIO(payload), allow_pickle=False)
    assert set(archive.files) == {
        "frequencies_hz",
        "hp_fd",
        "hc_fd",
        "times_s",
        "hp_td",
        "hc_td",
        "band_mask",
        "metadata_json",
    }
    assert np.array_equal(archive["frequencies_hz"], result.frequencies_hz)
    assert np.array_equal(archive["band_mask"], result.band_mask)
    metadata = json.loads(str(archive["metadata_json"].item()))
    assert metadata["template"] == "TaylorF2"
    assert metadata["parameters"]["mass1_msun"] == 30.0


def test_phase_alignment_removes_constant_and_linear_phase():
    frequencies = np.linspace(20.0, 512.0, 500)
    phase = 0.015 * frequencies + 2.0
    strain = np.abs(np.random.default_rng(0).normal(size=frequencies.size)) * np.exp(1j * phase)
    aligned = phase_alignment(frequencies, strain)
    assert aligned.reference_frequency_hz == pytest.approx(np.sqrt(20.0 * 512.0))
    assert np.max(np.abs(aligned.phase_rad)) < 1e-9


def test_comparison_tracks_common_grid_skips_and_metrics():
    params = BinaryParameters(
        mass1_msun=30.0,
        mass2_msun=25.0,
        distance_mpc=1000.0,
        inclination_rad=math.pi / 3.0,
        spin1z=0.2,
    )
    base = WaveformRequest("IMRPhenomD", params, STELLAR_GRID)
    primary = generate_waveform(base)
    comparison = compare_templates(
        base,
        ["IMRPhenomD", "TaylorT4", "TaylorF2"],
        precomputed={"IMRPhenomD": primary},
    )
    by_name = {item.template: item for item in comparison.items}
    assert by_name["IMRPhenomD"].result is primary
    assert by_name["TaylorF2"].status == "ok"
    assert by_name["TaylorT4"].status == "skipped"
    assert "non-spinning" in (by_name["TaylorT4"].error or "")
    assert len(comparison.successful_items) == 2

    successful = [item.result for item in comparison.successful_items]
    freqs = common_active_frequencies(successful)
    assert freqs.shape == (1969,)
    same = comparison_metrics(primary, primary)
    assert same["phase_rms_rad"] < 1e-9
    assert same["log_amplitude_rms"] < 1e-9

    scaled = replace(primary, hp_fd=primary.hp_fd * 2.0)
    metrics = comparison_metrics(primary, scaled)
    assert metrics["phase_rms_rad"] < 1e-9
    assert metrics["log_amplitude_rms"] == pytest.approx(math.log(2.0), rel=1e-6)


def test_waveform_run_is_saved_with_json_and_npz_artifacts(isolated_config):
    result = generate_waveform(WaveformRequest("TaylorF2", STELLAR_PARAMS, STELLAR_GRID))
    store = RunStore(isolated_config.runs_dir)
    run = save_waveform_run(store, result)
    assert run.module == "waveform"
    assert run.status == "completed"
    paths = {artifact.path for artifact in run.artifacts}
    assert paths == {"artifacts/waveform.json", "artifacts/waveform.npz"}
    assert store.artifact_path(run.run_id, "waveform.npz").is_file()
    assert store.artifact_path(run.run_id, "waveform.json").is_file()
    assert run.config["template"] == "TaylorF2"
    assert run.config["summary"]["nyquist_factor"] == 2
