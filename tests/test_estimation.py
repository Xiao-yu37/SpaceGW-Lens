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


def test_lensing_problem_noise_free_truth_and_pso_refinement():
    grid = WaveformGrid(4.0e-4, 2.2e-3, 1.0 / 2.0**18, 2)
    source = generate_waveform(
        WaveformRequest(
            "IMRPhenomD",
            BinaryParameters(3.0e4, 3.0e4, 6608.0, math.radians(60.0)),
            grid,
        )
    )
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
        _QuadraticProblem(), nlive=30, dlogz=2.0, seed=11, max_iterations=200
    )
    assert result.n_samples > 0
    assert result.samples.shape[1] == 2
    assert np.all(np.isfinite(result.samples))
    assert abs(result.median[0] - 1.0) < 0.5
    assert abs(result.median[1] - 2.0) < 0.5
    assert math.isfinite(result.log_evidence)
