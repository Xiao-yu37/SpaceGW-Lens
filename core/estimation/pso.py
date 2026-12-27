"""Particle swarm optimisation with global and ring topologies.

``PSO`` is the global-best baseline with clipping at the search bounds.
``RT-PSO-BR`` is the ring-topology variant with reflective boundaries
(Each particle's social target is the best personal best among itself and its
two ring neighbours).  Both use the same budget interface and seed handling so
they can be compared at equal swarm-size/iteration budgets.
"""
from __future__ import annotations

import time
from dataclasses import dataclass
from typing import Callable

import numpy as np


@dataclass(frozen=True)
class PSOConfig:
    particles: int = 24
    iterations: int = 60
    inertia_start: float = 0.9
    inertia_end: float = 0.4
    cognitive: float = 2.0
    social: float = 2.0
    topology: str = "global"
    reflection: bool = False
    seed: int = 0

    def validate(self) -> None:
        if self.particles < 2:
            raise ValueError("particles must be at least 2")
        if self.iterations < 1:
            raise ValueError("iterations must be at least 1")
        if not 0.0 <= self.inertia_end <= self.inertia_start:
            raise ValueError("inertia must satisfy 0 <= inertia_end <= inertia_start")
        if self.cognitive < 0.0 or self.social < 0.0:
            raise ValueError("cognitive/social coefficients must be non-negative")
        if self.topology not in {"global", "ring"}:
            raise ValueError("topology must be 'global' or 'ring'")


@dataclass(frozen=True)
class PSOResult:
    best_vector: np.ndarray
    best_objective: float
    history: tuple[float, ...]
    evaluations: int
    elapsed_seconds: float
    config: PSOConfig


@dataclass(frozen=True)
class RefinementResult:
    vector: np.ndarray
    objective: float
    success: bool
    iterations: int
    message: str
    elapsed_seconds: float


def _reflect(values: np.ndarray, low: np.ndarray, high: np.ndarray) -> np.ndarray:
    span = high - low
    shifted = np.mod(values - low, 2.0 * span)
    folded = np.where(shifted > span, 2.0 * span - shifted, shifted)
    return low + folded


def run_pso(
    objective: Callable[[np.ndarray], float],
    bounds: np.ndarray | list[tuple[float, float]],
    *,
    config: PSOConfig | None = None,
) -> PSOResult:
    config = config or PSOConfig()
    config.validate()
    bounds_array = np.asarray(bounds, dtype=float)
    if bounds_array.ndim != 2 or bounds_array.shape[1] != 2:
        raise ValueError("bounds must have shape (dimension, 2)")
    if np.any(bounds_array[:, 1] <= bounds_array[:, 0]):
        raise ValueError("each lower bound must be smaller than its upper bound")
    lower = bounds_array[:, 0]
    upper = bounds_array[:, 1]
    span = upper - lower
    dimension = bounds_array.shape[0]
    rng = np.random.default_rng(config.seed)
    started = time.perf_counter()

    positions = rng.uniform(lower, upper, size=(config.particles, dimension))
    velocities = rng.uniform(-0.1, 0.1, size=(config.particles, dimension)) * span
    values = np.empty(config.particles, dtype=float)
    for i in range(config.particles):
        value = float(objective(positions[i]))
        values[i] = value if np.isfinite(value) else 1.0e30
    pbest_positions = positions.copy()
    pbest_values = values.copy()
    best_index = int(np.argmin(pbest_values))
    gbest_position = pbest_positions[best_index].copy()
    gbest_value = float(pbest_values[best_index])
    history = [gbest_value]
    evaluations = config.particles

    for iteration in range(config.iterations):
        fraction = iteration / max(1, config.iterations - 1)
        inertia = config.inertia_start - fraction * (
            config.inertia_start - config.inertia_end
        )
        r1 = rng.random((config.particles, dimension))
        r2 = rng.random((config.particles, dimension))
        if config.topology == "global":
            social_targets = np.broadcast_to(gbest_position, positions.shape)
        else:
            social_targets = np.empty_like(positions)
            for i in range(config.particles):
                neighbours = (
                    (i - 1) % config.particles,
                    i,
                    (i + 1) % config.particles,
                )
                neighbour_best = min(neighbours, key=lambda index: pbest_values[index])
                social_targets[i] = pbest_positions[neighbour_best]

        velocities = (
            inertia * velocities
            + config.cognitive * r1 * (pbest_positions - positions)
            + config.social * r2 * (social_targets - positions)
        )
        proposed = positions + velocities
        if config.reflection:
            outside_low = proposed < lower
            outside_high = proposed > upper
            outside = outside_low | outside_high
            positions = _reflect(proposed, lower, upper)
            velocities = np.where(outside, -velocities, velocities)
        else:
            positions = np.clip(proposed, lower, upper)
            velocities = np.clip(velocities, -span, span)

        for i in range(config.particles):
            value = float(objective(positions[i]))
            evaluations += 1
            value = value if np.isfinite(value) else 1.0e30
            values[i] = value
            if value < pbest_values[i]:
                pbest_values[i] = value
                pbest_positions[i] = positions[i].copy()
            if value < gbest_value:
                gbest_value = value
                gbest_position = positions[i].copy()
        history.append(float(gbest_value))

    return PSOResult(
        best_vector=gbest_position,
        best_objective=float(gbest_value),
        history=tuple(history),
        evaluations=evaluations,
        elapsed_seconds=time.perf_counter() - started,
        config=config,
    )


def refine_local(
    objective: Callable[[np.ndarray], float],
    start: np.ndarray,
    bounds: np.ndarray | list[tuple[float, float]],
    *,
    max_iterations: int = 1500,
    x_tolerance: float = 1e-8,
    objective_tolerance: float = 1e-7,
) -> RefinementResult:
    """Deterministic bounded Nelder-Mead polish after a global search.

    PSO/RT-PSO-BR provide the global search; this optional deterministic stage
    resolves narrow basins.  It is reported separately so raw and polished
    results remain distinguishable.
    """
    from scipy.optimize import minimize

    bounds_array = np.asarray(bounds, dtype=float)
    start_array = np.clip(np.asarray(start, dtype=float), bounds_array[:, 0], bounds_array[:, 1])
    started = time.perf_counter()
    result = minimize(
        lambda vector: float(objective(vector)),
        start_array,
        method="Nelder-Mead",
        bounds=[tuple(row) for row in bounds_array],
        options={
            "maxiter": max_iterations,
            "xatol": x_tolerance,
            "fatol": objective_tolerance,
        },
    )
    return RefinementResult(
        vector=np.asarray(result.x, dtype=float),
        objective=float(result.fun),
        success=bool(result.success),
        iterations=int(getattr(result, "nit", 0)),
        message=str(getattr(result, "message", "")),
        elapsed_seconds=time.perf_counter() - started,
    )
