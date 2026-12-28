"""Bilby + Dynesty nested sampling for the fixed-source lens problem."""
from __future__ import annotations

import tempfile
import time
from dataclasses import dataclass

import numpy as np

from .problem import LensingEstimationProblem


@dataclass(frozen=True)
class BilbyDynestyResult:
    samples: np.ndarray
    median: np.ndarray
    lower: np.ndarray
    upper: np.ndarray
    best_vector: np.ndarray
    log_evidence: float
    log_evidence_err: float
    log_noise_evidence: float
    log_bayes_factor: float
    n_samples: int
    elapsed_seconds: float
    nlive: int
    dlogz: float
    seed: int


def _make_likelihood(problem: LensingEstimationProblem):
    from bilby.core.likelihood import Likelihood

    class LensBilbyLikelihood(Likelihood):
        def __init__(self):
            self.problem = problem
            self.names = list(problem.parameter_names)
            super().__init__(
                parameters={
                    name: float(value)
                    for name, value in zip(self.names, problem.true_vector)
                }
            )

        def _vector(self, parameters=None) -> np.ndarray:
            source = self.parameters if parameters is None else parameters
            return np.asarray([float(source[name]) for name in self.names], dtype=float)

        def log_likelihood(self, parameters=None) -> float:
            return float(self.problem.log_likelihood(self._vector(parameters)))

        def noise_log_likelihood(self, parameters=None) -> float:
            return float(self.problem.noise_log_likelihood())

        def log_likelihood_ratio(self, parameters=None) -> float:
            return float(self.problem.log_likelihood_ratio(self._vector(parameters)))

    return LensBilbyLikelihood()


def run_bilby_dynesty(
    problem: LensingEstimationProblem,
    *,
    nlive: int = 100,
    dlogz: float = 0.5,
    seed: int = 1234,
    label: str = "spacegw_lens",
    max_iterations: int | None = None,
) -> BilbyDynestyResult:
    """Run real Bilby priors + likelihood with Bilby's Dynesty wrapper."""
    if nlive < 10:
        raise ValueError("nlive must be at least 10")
    if dlogz <= 0.0:
        raise ValueError("dlogz must be positive")
    from bilby.core.prior import PriorDict, Uniform
    from bilby.core.sampler import run_sampler

    priors = PriorDict()
    for parameter in problem.search_parameters:
        priors[parameter.name] = Uniform(
            parameter.search_low,
            parameter.search_high,
            name=parameter.name,
            latex_label=parameter.label,
        )
    likelihood = _make_likelihood(problem)
    started = time.perf_counter()
    with tempfile.TemporaryDirectory(prefix="spacegw_bilby_") as tmpdir:
        kwargs = dict(
            likelihood=likelihood,
            priors=priors,
            sampler="dynesty",
            outdir=tmpdir,
            label=label,
            save=False,
            plot=False,
            use_ratio=False,
            nlive=int(nlive),
            dlogz=float(dlogz),
            # Bilby's Dynesty wrapper warns when both rstate and seed are
            # supplied and ignores seed.  Seed the actual Dynesty generator
            # explicitly so repeated runs with the same seed are reproducible.
            rstate=np.random.default_rng(int(seed)),
            clean=True,
        )
        if max_iterations is not None:
            kwargs["maxiter"] = int(max_iterations)
        # Bilby's rwalk proposal also draws from NumPy's global generator.
        # Seed that generator for the duration of the run as well, then restore
        # the caller's RNG state.
        previous_np_state = np.random.get_state()
        np.random.seed(int(seed))
        try:
            result = run_sampler(**kwargs)
        finally:
            np.random.set_state(previous_np_state)
    elapsed = time.perf_counter() - started
    posterior = result.posterior
    samples = posterior[list(problem.parameter_names)].to_numpy(dtype=float)
    if samples.size == 0:
        raise RuntimeError("Bilby+Dynesty returned no posterior samples")
    best_index = int(np.argmax(posterior["log_likelihood"].to_numpy(dtype=float)))
    best_vector = samples[best_index].copy()
    median = np.median(samples, axis=0)
    lower = np.quantile(samples, 0.16, axis=0)
    upper = np.quantile(samples, 0.84, axis=0)
    log_evidence = getattr(result, "log_evidence", None)
    log_evidence_err = getattr(result, "log_evidence_err", None)
    log_noise_evidence = getattr(result, "log_noise_evidence", None)
    log_bayes_factor = getattr(result, "log_bayes_factor", None)
    return BilbyDynestyResult(
        samples=np.asarray(samples, dtype=float),
        median=np.asarray(median, dtype=float),
        lower=np.asarray(lower, dtype=float),
        upper=np.asarray(upper, dtype=float),
        best_vector=np.asarray(best_vector, dtype=float),
        log_evidence=float(log_evidence) if log_evidence is not None else float("nan"),
        log_evidence_err=float(log_evidence_err) if log_evidence_err is not None else float("nan"),
        log_noise_evidence=(
            float(log_noise_evidence) if log_noise_evidence is not None else float("nan")
        ),
        log_bayes_factor=float(log_bayes_factor) if log_bayes_factor is not None else float("nan"),
        n_samples=int(samples.shape[0]),
        elapsed_seconds=elapsed,
        nlive=int(nlive),
        dlogz=float(dlogz),
        seed=int(seed),
    )
