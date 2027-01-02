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
    prior_volume_fraction: float = 1.0
    log_evidence_full_prior: float = float("nan")
    external_samples: np.ndarray | None = None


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


def _make_transformed_likelihood(problem: LensingEstimationProblem, names, to_problem):
    """A Bilby likelihood whose coordinates are mapped to the problem space."""
    from bilby.core.likelihood import Likelihood

    class TransformedLensLikelihood(Likelihood):
        def __init__(self):
            self.problem = problem
            self.names = list(names)
            super().__init__(parameters={name: 0.0 for name in self.names})

        def _external(self, parameters=None) -> np.ndarray:
            source = self.parameters if parameters is None else parameters
            return np.asarray([float(source[name]) for name in self.names], dtype=float)

        def _mapped(self, parameters=None) -> np.ndarray:
            return np.asarray(to_problem(self._external(parameters)), dtype=float)

        def log_likelihood(self, parameters=None) -> float:
            return float(self.problem.log_likelihood(self._mapped(parameters)))

        def noise_log_likelihood(self, parameters=None) -> float:
            return float(self.problem.noise_log_likelihood())

        def log_likelihood_ratio(self, parameters=None) -> float:
            return float(
                self.problem.log_likelihood(self._mapped(parameters))
                - self.problem.noise_log_likelihood()
            )

    return TransformedLensLikelihood()


def run_bilby_dynesty(
    problem: LensingEstimationProblem,
    *,
    nlive: int = 100,
    dlogz: float = 0.5,
    seed: int = 1234,
    label: str = "spacegw_lens",
    max_iterations: int | None = None,
    sampler_kwargs: dict | None = None,
    prior_bounds: dict[str, tuple[float, float]] | None = None,
    reparameterization: dict | None = None,
) -> BilbyDynestyResult:
    """Run real Bilby priors + likelihood with Bilby's Dynesty wrapper.

    ``sampler_kwargs`` is forwarded to Bilby's Dynesty wrapper and can select
    the Dynesty proposal/bounding method (for example ``{"sample": "unif",
    "bound": "multi"}``).  The defaults remain Bilby's own defaults.

    ``prior_bounds`` optionally narrows the uniform prior, in search
    coordinates, per parameter.  It is used for focused (local) posterior
    validation.  The returned ``prior_volume_fraction`` is the focused prior
    volume divided by the full problem prior volume; ``log_evidence`` is for
    the focused prior and ``log_evidence_full_prior`` additionally adds
    ``log(fraction)``.  That correction is exact only when the focused region
    contains all posterior mass; the caller must verify that condition before
    interpreting the corrected evidence.

    ``reparameterization`` is an advanced alternative to ``prior_bounds`` for
    a focused posterior whose support is a slanted ridge in the problem
    coordinates.  It must provide: ``names`` (external parameter names),
    ``priors`` (external uniform bounds), ``to_problem`` (callable from an
    external vector to a problem-space vector), and
    ``prior_volume_fraction`` (mapped prior volume divided by the full problem
    prior volume; the caller includes the Jacobian).  The returned samples are
    mapped back to problem coordinates and ``external_samples`` keeps the
    sampler coordinates.  The evidence correction is valid only when the
    mapped prior region contains all posterior mass.
    """
    if nlive < 10:
        raise ValueError("nlive must be at least 10")
    if dlogz <= 0.0:
        raise ValueError("dlogz must be positive")
    from bilby.core.prior import PriorDict, Uniform
    from bilby.core.sampler import run_sampler

    if reparameterization is not None:
        if prior_bounds:
            raise ValueError(
                "use either prior_bounds or reparameterization, not both"
            )
        external_names = tuple(reparameterization["names"])
        external_prior_bounds = dict(reparameterization["priors"])
        if set(external_names) != set(external_prior_bounds):
            raise ValueError(
                "reparameterization names and priors must contain the same parameters"
            )
        if len(external_names) != len(problem.parameter_names):
            raise ValueError(
                "reparameterization must have the same dimension as the problem"
            )
        to_problem = reparameterization["to_problem"]
        prior_volume_fraction = float(
            reparameterization["prior_volume_fraction"]
        )
        if not 0.0 < prior_volume_fraction <= 1.0:
            raise ValueError(
                "reparameterization prior_volume_fraction must lie in (0, 1]"
            )
        priors = PriorDict()
        for name in external_names:
            low, high = (float(v) for v in external_prior_bounds[name])
            if not low < high:
                raise ValueError(
                    f"external prior bounds for {name} must be ordered"
                )
            priors[name] = Uniform(low, high, name=name)
        likelihood = _make_transformed_likelihood(
            problem, external_names, to_problem
        )
    else:
        prior_bounds = dict(prior_bounds or {})
        unknown_parameters = set(prior_bounds) - set(problem.parameter_names)
        if unknown_parameters:
            raise ValueError(
                "prior_bounds contains unknown parameters: "
                + ", ".join(sorted(unknown_parameters))
            )
        priors = PriorDict()
        full_volume = 1.0
        focused_volume = 1.0
        for parameter in problem.search_parameters:
            full_volume *= parameter.search_high - parameter.search_low
            if parameter.name in prior_bounds:
                low, high = (float(v) for v in prior_bounds[parameter.name])
                if not (
                    parameter.search_low <= low < high <= parameter.search_high
                ):
                    raise ValueError(
                        f"prior_bounds for {parameter.name} must be ordered and "
                        "lie inside the full search bounds"
                    )
            else:
                low, high = parameter.search_low, parameter.search_high
            focused_volume *= high - low
            priors[parameter.name] = Uniform(
                low,
                high,
                name=parameter.name,
                latex_label=parameter.label,
            )
        prior_volume_fraction = float(focused_volume / full_volume)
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
        if sampler_kwargs:
            duplicate = set(kwargs) & set(sampler_kwargs)
            if duplicate:
                raise ValueError(
                    "sampler_kwargs may not override managed keys: "
                    + ", ".join(sorted(duplicate))
                )
            kwargs.update(sampler_kwargs)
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
    if reparameterization is not None:
        external_samples = posterior[list(external_names)].to_numpy(dtype=float)
        samples = np.asarray(
            [to_problem(row) for row in external_samples], dtype=float
        )
    else:
        external_samples = None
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
    log_evidence_value = float(log_evidence) if log_evidence is not None else float("nan")
    log_evidence_full_prior = (
        log_evidence_value + float(np.log(prior_volume_fraction))
        if np.isfinite(log_evidence_value) and prior_volume_fraction > 0.0
        else float("nan")
    )
    return BilbyDynestyResult(
        samples=np.asarray(samples, dtype=float),
        median=np.asarray(median, dtype=float),
        lower=np.asarray(lower, dtype=float),
        upper=np.asarray(upper, dtype=float),
        best_vector=np.asarray(best_vector, dtype=float),
        log_evidence=log_evidence_value,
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
        prior_volume_fraction=prior_volume_fraction,
        log_evidence_full_prior=log_evidence_full_prior,
        external_samples=external_samples,
    )
