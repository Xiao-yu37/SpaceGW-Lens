"""Run the 20-repeat PSO / RT-PSO-BR comparison used by the guide.

The benchmark uses the same fixed-source 3e4+3e4 low-frequency example, no
noise, frequency stride 8 (59 active bins), 32 particles x 80 iterations and
the same local refinement.  Each repeat is an independent real PSO run.

Run from the repository root:
    PYTHONPATH=. .venv/bin/python scripts/guide_pso_benchmark.py
"""
from __future__ import annotations

import json
import math
from concurrent.futures import ProcessPoolExecutor, as_completed
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "docs" / "images" / "guide"
DATA = ROOT / "docs" / "data"
OUT.mkdir(parents=True, exist_ok=True)
DATA.mkdir(parents=True, exist_ok=True)

TRUE_MASS = 1.0e8
TRUE_Y = 1.0
TRUE_LOG_MASS = 8.0
PARTICLES = 32
ITERATIONS = 80
STRIDE = 8
REPEATS = 20
SEED_BASE = 42


def worker(args: tuple[str, int]) -> dict:
    algorithm, seed = args
    from core.estimation import PSOConfig, build_lensing_problem, refine_local, run_pso
    from core.examples import _demo_source

    source = _demo_source()
    problem = build_lensing_problem(
        "point_mass",
        source,
        true_mass_lens_msun=TRUE_MASS,
        true_y=TRUE_Y,
        noise=False,
        frequency_stride=STRIDE,
    )
    if algorithm == "PSO":
        config = PSOConfig(
            particles=PARTICLES,
            iterations=ITERATIONS,
            topology="global",
            reflection=False,
            seed=seed,
        )
    else:
        config = PSOConfig(
            particles=PARTICLES,
            iterations=ITERATIONS,
            topology="ring",
            reflection=True,
            seed=seed,
        )
    raw = run_pso(problem.chi2, problem.bounds, config=config)
    refined = refine_local(problem.chi2, raw.best_vector, problem.bounds)
    raw_physical = problem.lens_parameters_from_vector(raw.best_vector)
    final_physical = problem.lens_parameters_from_vector(refined.vector)
    raw_log_mass = float(np.log10(raw_physical.mass_lens_msun))
    final_log_mass = float(np.log10(final_physical.mass_lens_msun))
    return {
        "algorithm": algorithm,
        "seed": seed,
        "raw_log10_mass": raw_log_mass,
        "raw_y": float(raw_physical.source_position_y),
        "final_log10_mass": final_log_mass,
        "final_y": float(final_physical.source_position_y),
        "raw_objective": float(raw.best_objective),
        "final_objective": float(refined.objective),
        "raw_success": bool(abs(raw_log_mass - TRUE_LOG_MASS) <= 0.01 and abs(raw_physical.source_position_y - TRUE_Y) <= 0.01),
        "final_success": bool(abs(final_log_mass - TRUE_LOG_MASS) <= 0.01 and abs(final_physical.source_position_y - TRUE_Y) <= 0.01),
        "refine_success": bool(refined.success),
        "evaluations": int(raw.evaluations),
        "raw_seconds": float(raw.elapsed_seconds),
        "refine_seconds": float(refined.elapsed_seconds),
        "history": list(raw.history),
    }


def summarize(records: list[dict]) -> dict:
    final_mass = np.array([10.0 ** row["final_log10_mass"] for row in records])
    raw_mass = np.array([10.0 ** row["raw_log10_mass"] for row in records])
    final_y = np.array([row["final_y"] for row in records])
    raw_y = np.array([row["raw_y"] for row in records])
    return {
        "repeats": len(records),
        "mean_final_log10_mass": float(np.mean([row["final_log10_mass"] for row in records])),
        "mass_mean_relative_error": float(np.mean(np.abs(final_mass - TRUE_MASS) / TRUE_MASS)),
        "y_mean_absolute_error": float(np.mean(np.abs(final_y - TRUE_Y))),
        "mean_final_objective": float(np.mean([row["final_objective"] for row in records])),
        "std_final_objective": float(np.std([row["final_objective"] for row in records])),
        "mean_raw_objective": float(np.mean([row["raw_objective"] for row in records])),
        "std_raw_objective": float(np.std([row["raw_objective"] for row in records])),
        "mean_run_seconds": float(np.mean([row["raw_seconds"] + row["refine_seconds"] for row in records])),
        "success_rate": float(np.mean([row["final_success"] for row in records])),
        "raw_success_rate": float(np.mean([row["raw_success"] for row in records])),
        "raw_mass_mean_relative_error": float(np.mean(np.abs(raw_mass - TRUE_MASS) / TRUE_MASS)),
        "raw_y_mean_absolute_error": float(np.mean(np.abs(raw_y - TRUE_Y))),
        "median_history": list(np.median(np.asarray([row["history"] for row in records]), axis=0)),
    }


def main() -> None:
    tasks = [(name, SEED_BASE + index) for name in ("PSO", "RT-PSO-BR") for index in range(REPEATS)]
    records: list[dict] = []
    with ProcessPoolExecutor(max_workers=8) as executor:
        futures = [executor.submit(worker, task) for task in tasks]
        for future in as_completed(futures):
            record = future.result()
            records.append(record)
            print(
                f"{record['algorithm']} seed={record['seed']} "
                f"final_logM={record['final_log10_mass']:.6f} y={record['final_y']:.6f} "
                f"objective={record['final_objective']:.4g}",
                flush=True,
            )
    records.sort(key=lambda row: (row["algorithm"], row["seed"]))
    by_algorithm = {
        name: summarize([row for row in records if row["algorithm"] == name])
        for name in ("PSO", "RT-PSO-BR")
    }

    fig, ax = plt.subplots(figsize=(9.2, 4.6), facecolor="white")
    for name, color in (("PSO", "#2c7fb8"), ("RT-PSO-BR", "#d95f0e")):
        history = np.asarray(by_algorithm[name]["median_history"], dtype=float)
        ax.plot(np.arange(history.size), history, color=color, lw=1.4, label=f"{name} median (20 repeats)")
    ax.set_yscale("log")
    ax.set_xlabel("Iteration")
    ax.set_ylabel("Best objective (median)")
    ax.set_title("PSO vs RT-PSO-BR: median convergence over 20 repeats")
    ax.grid(True, alpha=0.2)
    ax.legend(frameon=False, fontsize=8)
    fig.savefig(OUT / "05_pso_rt_convergence.png", dpi=160, facecolor="white", bbox_inches="tight")
    plt.close(fig)

    fig, (ax_mass, ax_y) = plt.subplots(1, 2, figsize=(12.4, 4.8), facecolor="white")
    for name, color in (("PSO", "#2c7fb8"), ("RT-PSO-BR", "#d95f0e")):
        values = [row for row in records if row["algorithm"] == name]
        ax_mass.boxplot([row["final_log10_mass"] for row in values], positions=[1 if name == "PSO" else 2], widths=0.55, patch_artist=True, boxprops=dict(facecolor=color, alpha=0.35), medianprops=dict(color="black"))
        ax_y.boxplot([row["final_y"] for row in values], positions=[1 if name == "PSO" else 2], widths=0.55, patch_artist=True, boxprops=dict(facecolor=color, alpha=0.35), medianprops=dict(color="black"))
    ax_mass.axhline(TRUE_LOG_MASS, color="black", ls="--", lw=1.0)
    ax_mass.set_xticks([1, 2], ["PSO", "RT-PSO-BR"])
    ax_mass.set_ylabel("recovered log10(M_L / M_sun)")
    ax_mass.set_title("Refined lens mass over 20 repeats")
    ax_mass.grid(True, axis="y", alpha=0.2)
    ax_y.axhline(TRUE_Y, color="black", ls="--", lw=1.0)
    ax_y.set_xticks([1, 2], ["PSO", "RT-PSO-BR"])
    ax_y.set_ylabel("recovered y")
    ax_y.set_title("Refined source position over 20 repeats")
    ax_y.grid(True, axis="y", alpha=0.2)
    fig.tight_layout()
    fig.savefig(OUT / "05_pso_rt_boxplot.png", dpi=160, facecolor="white", bbox_inches="tight")
    plt.close(fig)

    fig, ax = plt.subplots(figsize=(7.2, 4.4), facecolor="white")
    names = ["PSO", "RT-PSO-BR"]
    x = np.arange(len(names))
    width = 0.34
    mass_errors = [by_algorithm[name]["mass_mean_relative_error"] for name in names]
    y_errors = [by_algorithm[name]["y_mean_absolute_error"] for name in names]
    ax.bar(x - width / 2, mass_errors, width, label="mass mean relative error", color="#2c7fb8")
    ax.bar(x + width / 2, y_errors, width, label="y mean absolute error", color="#d95f0e")
    ax.set_xticks(x, names)
    ax.set_ylabel("Error")
    ax.set_yscale("log")
    ax.set_title("PSO vs RT-PSO-BR: final recovery error (20 repeats)")
    ax.legend(frameon=False, fontsize=8)
    ax.grid(True, axis="y", alpha=0.2)
    fig.savefig(OUT / "05_pso_rt_error.png", dpi=160, facecolor="white", bbox_inches="tight")
    plt.close(fig)

    payload = {
        "setup": {
            "source": "IMRPhenomD 3e4+3e4 Msun, D_L=6608 Mpc, LISA, low-frequency inspiral segment",
            "lens": {"kind": "point_mass", "mass_lens_msun": TRUE_MASS, "y": TRUE_Y},
            "noise": False,
            "frequency_stride": STRIDE,
            "active_frequency_bins": 59,
            "particles": PARTICLES,
            "iterations": ITERATIONS,
            "repeats": REPEATS,
            "seed_base": SEED_BASE,
            "refinement": "bounded Nelder-Mead after each raw PSO run",
            "success_definition": "|log10(M_L)-8| <= 0.01 and |y-1| <= 0.01 after refinement",
        },
        "summary": by_algorithm,
        "records": records,
    }
    (DATA / "guide_pso_benchmark.json").write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps(by_algorithm, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
