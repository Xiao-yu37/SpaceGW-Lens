from __future__ import annotations

import math

import numpy as np
import pytest

from core.estimation import (
    PSOConfig,
    SearchParameter,
    build_lensing_problem,
    refine_local,
    run_bilby_dynesty,
    run_pso,
)
from core.waveform import BinaryParameters, WaveformGrid, WaveformRequest, generate_waveform


def test_pso_and_ring_reflection_converge_on_sphere():
    bounds = [(-2.0, 3.0), (-3.0, 2.0)]
    objective = lambda vector: float(np.sum((vector - np.array([0.7, -1.2])) ** 2))
    for topology, reflection in [("global", False), ("ring", True)]:
        config = PSOConfig(
            particles=20, iterations=50, topology=topology, reflection=reflection, seed=7
        )
        result = run_pso(objective, bounds, config=config)
        assert np.all(result.best_vector >= np.array([-2.0, -3.0]))
        assert np.all(result.best_vector <= np.array([3.0, 2.0]))
        assert result.best_objective < 1e-4
        assert len(result.history) == 51


def test_reflection_keeps_an_outside_minimum_in_bounds():
    bounds = [(0.0, 1.0)]
    objective = lambda vector: float((vector[0] - 2.0) ** 2)
    result = run_pso(
        objective, bounds,
        config=PSOConfig(particles=8, iterations=10, topology="ring", reflection=True, seed=1),
    )
    assert 0.0 <= result.best_vector[0] <= 1.0


def _lisa_source():
    grid = WaveformGrid(4.0e-4, 2.2e-3, 1.0 / 2.0**18, 2)
    return generate_waveform(
        WaveformRequest(
            "IMRPhenomD",
            BinaryParameters(3.0e4, 3.0e4, 6608.0, math.radians(60.0)),
            grid,
        )
    )


def test_lensing_problem_noise_free_truth_and_pso_refinement():
    source = _lisa_source()
    problem = build_lensing_problem(
        "point_mass",
        source,
        true_mass_lens_msun=1.0e8,
        true_y=1.0,
        noise=False,
        frequency_stride=4,
    )
    assert problem.frequencies_hz.size == 118
    assert problem.chi2(problem.true_vector) == pytest.approx(0.0, abs=1e-6)
    raw = run_pso(
        problem.chi2, problem.bounds,
        config=PSOConfig(particles=24, iterations=50, topology="ring", reflection=True, seed=42),
    )
    refined = refine_local(problem.chi2, raw.best_vector, problem.bounds)
    physical = problem.lens_parameters_from_vector(refined.vector)
    assert abs(np.log10(physical.mass_lens_msun) - 8.0) < 2e-3
    assert abs(physical.source_position_y - 1.0) < 2e-3


def test_gaussian_noise_variance_reproducibility_likelihood_and_chi2():
    source = _lisa_source()
    kwargs = dict(
        lens_kind="point_mass",
        source=source,
        true_mass_lens_msun=1.0e8,
        true_y=1.0,
        noise=True,
        noise_seed=20261227,
        frequency_stride=4,
    )
    first = build_lensing_problem(**kwargs)
    second = build_lensing_problem(**kwargs)
    np.testing.assert_allclose(first.data_hp_fd, second.data_hp_fd, rtol=0.0, atol=0.0)
    np.testing.assert_allclose(
        first.data_hp_fd - first.signal_hp_fd,
        second.data_hp_fd - second.signal_hp_fd,
        rtol=0.0,
        atol=0.0,
    )

    noise = first.data_hp_fd - first.signal_hp_fd
    variance = first.psd_active / (4.0 * first.delta_f_hz)
    normalized_real = noise.real / np.sqrt(variance)
    normalized_imag = noise.imag / np.sqrt(variance)
    for component in (normalized_real, normalized_imag):
        assert abs(float(np.mean(component))) < 0.2
        assert abs(float(np.var(component, ddof=1)) - 1.0) < 0.25

    dof = 2 * first.frequencies_hz.size
    chi2_at_truth = first.chi2(first.true_vector)
    assert 0.6 * dof < chi2_at_truth < 1.4 * dof

    expected_norm = float(
        -np.sum(np.log(2.0 * np.pi * first.psd_active / (4.0 * first.delta_f_hz)))
    )
    assert first._log_likelihood_normalisation == pytest.approx(expected_norm)
    assert first.log_likelihood(first.true_vector) == pytest.approx(
        -0.5 * chi2_at_truth + expected_norm
    )


def test_noise_chi2_mean_matches_dof_over_seeds():
    source = _lisa_source()
    ratios = []
    for seed in range(20):
        problem = build_lensing_problem(
            "point_mass",
            source,
            true_mass_lens_msun=1.0e8,
            true_y=1.0,
            noise=True,
            noise_seed=seed,
            frequency_stride=4,
        )
        dof = 2 * problem.frequencies_hz.size
        ratios.append(problem.chi2(problem.true_vector) / dof)
    assert abs(float(np.mean(ratios)) - 1.0) < 0.10
    assert abs(float(np.std(ratios, ddof=1)) - math.sqrt(2.0 / dof)) < 0.06


def test_noisy_and_noiseless_point_mass_recovery_agree():
    source = _lisa_source()
    common = dict(
        lens_kind="point_mass",
        source=source,
        true_mass_lens_msun=1.0e8,
        true_y=1.0,
        frequency_stride=8,
    )
    noise_free = build_lensing_problem(**common, noise=False)
    noisy = build_lensing_problem(**common, noise=True, noise_seed=20261227)
    config = PSOConfig(
        particles=24,
        iterations=50,
        topology="ring",
        reflection=True,
        seed=42,
    )
    recovered = []
    for problem in (noise_free, noisy):
        raw = run_pso(problem.chi2, problem.bounds, config=config)
        refined = refine_local(problem.chi2, raw.best_vector, problem.bounds)
        physical = problem.lens_parameters_from_vector(refined.vector)
        recovered.append((physical.mass_lens_msun, physical.source_position_y))
        assert abs(np.log10(physical.mass_lens_msun) - 8.0) < 5e-2
        assert abs(physical.source_position_y - 1.0) < 5e-2
    assert abs(np.log10(recovered[0][0]) - np.log10(recovered[1][0])) < 8e-2
    assert abs(recovered[0][1] - recovered[1][1]) < 8e-2


def test_estimation_problem_accepts_lens_redshift_and_sis_distances():
    source = _lisa_source()
    problem = build_lensing_problem(
        "sis",
        source,
        true_sigma_v_kms=20.0,
        true_y=0.5,
        true_z_lens=0.1,
        true_d_l_mpc=800.0,
        true_d_s_mpc=1600.0,
        true_d_ls_mpc=800.0,
        noise=False,
        frequency_stride=8,
    )
    assert problem.true_parameters.z_lens == pytest.approx(0.1)
    assert problem.true_parameters.d_l_mpc == pytest.approx(800.0)
    assert problem.true_parameters.d_s_mpc == pytest.approx(1600.0)
    assert problem.true_parameters.d_ls_mpc == pytest.approx(800.0)


def test_custom_detector_flows_through_problem_noise_and_summary():
    source = _lisa_source()
    custom = {
        "arm_length_m": 1.0e9,
        "acc_noise_level": 1.0e-15,
        "oms_noise_level": 5.0e-12,
    }
    problem = build_lensing_problem(
        "point_mass",
        source,
        true_mass_lens_msun=1.0e8,
        true_y=1.0,
        detector_key="custom",
        detector_parameters=custom,
        noise=True,
        noise_seed=20261227,
        frequency_stride=8,
    )
    assert problem.psd_result.detector == "custom"
    for key, value in custom.items():
        assert problem.psd_result.parameters[key] == value
    summary = problem.summary()
    assert summary["psd_parameters"]["arm_length_m"] == custom["arm_length_m"]
    assert math.isfinite(problem.true_snr()) and problem.true_snr() > 0.0

    noise = problem.data_hp_fd - problem.signal_hp_fd
    variance = problem.psd_active / (4.0 * problem.delta_f_hz)
    assert abs(float(np.mean(noise.real / np.sqrt(variance)))) < 0.4
    assert abs(float(np.var(noise.real / np.sqrt(variance), ddof=1)) - 1.0) < 0.5


def test_sis_aliased_true_parameters_are_rejected():
    source = _lisa_source()
    with pytest.raises(ValueError, match="混叠|条纹|SIS"):
        build_lensing_problem(
            "sis",
            source,
            true_sigma_v_kms=200.0,
            true_y=0.5,
            sigma_bounds_kms=(10.0, 1000.0),
            noise=False,
            frequency_stride=1,
        )


class _QuadraticProblem:
    def __init__(self):
        self.search_parameters = (
            SearchParameter("x", "x", -5.0, 5.0, 1.0, False),
            SearchParameter("y", "y", -5.0, 5.0, 2.0, False),
        )
        self.true_vector = np.array([1.0, 2.0])

    @property
    def parameter_names(self):
        return ("x", "y")

    def log_likelihood(self, vector):
        values = np.asarray(vector, dtype=float)
        return float(-0.5 * np.sum((values - self.true_vector) ** 2))

    def noise_log_likelihood(self):
        return float(-0.5 * np.sum(self.true_vector**2))

    def log_likelihood_ratio(self, vector):
        return self.log_likelihood(vector) - self.noise_log_likelihood()


def test_bilby_dynesty_wrapper_returns_real_posterior_samples():
    pytest.importorskip("bilby")
    result = run_bilby_dynesty(
        _QuadraticProblem(), nlive=100, dlogz=0.5, seed=11, max_iterations=1000
    )
    assert result.n_samples > 0
    assert result.samples.shape[1] == 2
    assert np.all(np.isfinite(result.samples))
    assert abs(result.median[0] - 1.0) < 0.5
    assert abs(result.median[1] - 2.0) < 0.5
    assert math.isfinite(result.log_evidence)
