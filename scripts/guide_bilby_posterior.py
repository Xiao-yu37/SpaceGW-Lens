"""Run the real Bilby + Dynesty posterior used in the system guide.

The source is the 3e4+3e4 low-frequency LISA example.  The search is the
2-D fixed-source lens problem (log10 M_L, y), with a PSD-coloured Gaussian
noise realisation.  Bilby returns equal-weight posterior samples after
resampling the nested-sampling chain; this script saves those samples,
the sampling metadata, and a 2-D marginal figure.

The main guide figure uses the high-SNR 6608 Mpc demo source (SNR ~115,
472 bins).  Its full-prior posterior is a long, very thin ridge in
(log10 M_L, y): the two parameters are strongly degenerate, and both the
full-prior and a small axis-aligned focused box versions are impractical or
truncate the ridge.  The script therefore samples the same likelihood in a
rotated local coordinate system

    u = y,
    v = log10(M_L) - [8.0 + slope * (u - 1.0)],

with a uniform prior on u in [0.80, 1.20] and v in [-0.01, 0.01].  The
mapping has unit Jacobian, so the mapped prior volume fraction is
(0.40 * 0.02) / 19.8.  The prior region is centered on the PSO solution of
section 7.4 and covers the full ridge; the guide states the focused-prior
caveat explicitly.  The full-prior high-SNR attempts are documented as a
limitation, not published as a posterior.

A full-prior low-SNR control (source at 100000 Mpc, SNR ~7.6) is also saved
as ``guide_bilby_posterior_fullprior_low_snr.*``; it converges but is
prior-dominated, so it is not the main figure.

Run from the repository root (defaults reproduce the focused high-SNR ridge
run):
    PYTHONPATH=. .venv/bin/python scripts/guide_bilby_posterior.py
"""
from __future__ import annotations

import argparse
import json
import math
import time
from datetime import datetime, timezone
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
from matplotlib.gridspec import GridSpec

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "docs" / "images" / "guide"
DATA = ROOT / "docs" / "data"
OUT.mkdir(parents=True, exist_ok=True)
DATA.mkdir(parents=True, exist_ok=True)


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser()
    parser.add_argument("--stride", type=int, default=1)
    parser.add_argument("--noise", action="store_true", default=True)
    parser.add_argument("--no-noise", dest="noise", action="store_false")
    parser.add_argument("--distance-mpc", type=float, default=6608.0)
    parser.add_argument("--nlive", type=int, default=200)
    parser.add_argument("--dlogz", type=float, default=0.5)
    parser.add_argument("--sample", type=str, default="unif")
    parser.add_argument("--bound", type=str, default="multi")
    parser.add_argument("--seed", type=int, default=20261231)
    parser.add_argument("--noise-seed", type=int, default=20261231)
    parser.add_argument("--ridge-y-low", type=float, default=0.80)
    parser.add_argument("--ridge-y-high", type=float, default=1.20)
    parser.add_argument("--ridge-log10-mass-at-y1", type=float, default=8.0)
    parser.add_argument("--ridge-slope", type=float, default=-0.465)
    parser.add_argument("--ridge-perp-halfwidth", type=float, default=0.01)
    return parser.parse_args()


def posterior_figure(samples: np.ndarray, true_vector: np.ndarray, summary: dict) -> None:
    labels = [r"$\log_{10}(M_L/M_\odot)$", r"$y$"]
    fig = plt.figure(figsize=(8.4, 8.0), facecolor="white")
    gs = GridSpec(
        2, 2, width_ratios=[4.2, 1.1], height_ratios=[1.1, 4.2],
        hspace=0.05, wspace=0.05, left=0.10, right=0.98, bottom=0.10, top=0.80,
    )
    ax = fig.add_subplot(gs[1, 0])
    ax_x = fig.add_subplot(gs[0, 0], sharex=ax)
    ax_y = fig.add_subplot(gs[1, 1], sharey=ax)

    x, y = samples[:, 0], samples[:, 1]
    # 68% and 95% highest-density regions from a 2-D KDE.  A KDE avoids the
    # discrete-level collisions of a small histogram with only a few hundred
    # equal-weight samples.
    from scipy.stats import gaussian_kde

    x_min, x_max = float(x.min()), float(x.max())
    y_min, y_max = float(y.min()), float(y.max())
    x_pad = max(0.08 * (x_max - x_min), 1e-6)
    y_pad = max(0.08 * (y_max - y_min), 1e-6)
    gx = np.linspace(x_min - x_pad, x_max + x_pad, 220)
    gy = np.linspace(y_min - y_pad, y_max + y_pad, 220)
    xx, yy = np.meshgrid(gx, gy)
    density = gaussian_kde(samples.T)(
        np.vstack([xx.ravel(), yy.ravel()])
    ).reshape(xx.shape)
    flat_density = density.ravel()
    order = np.argsort(flat_density)[::-1]
    cumulative = np.cumsum(flat_density[order])
    cumulative /= max(cumulative[-1], 1e-300)
    index_68 = min(int(np.searchsorted(cumulative, 0.68)), flat_density.size - 1)
    index_95 = min(int(np.searchsorted(cumulative, 0.95)), flat_density.size - 1)
    level_68 = float(flat_density[order[index_68]])
    level_95 = float(flat_density[order[index_95]])
    top = float(density.max()) * 1.01
    level_68 = min(level_68, top * 0.999)
    level_95 = min(level_95, level_68 * 0.99)
    ax.contourf(
        xx, yy, density,
        levels=[level_95, level_68, top],
        colors=["#cfe6f2", "#6bb3d6"], alpha=0.95,
    )
    ax.contour(
        xx, yy, density,
        levels=[level_95, level_68],
        colors=["#236b94", "#236b94"], linewidths=[1.0, 1.4],
    )
    ax.scatter(x, y, s=2.5, color="#173d55", alpha=0.16, linewidths=0, rasterized=True)
    ax.axvline(true_vector[0], color="#d65f00", lw=1.2, ls="--")
    ax.axhline(true_vector[1], color="#d65f00", lw=1.2, ls="--")
    ax.plot(true_vector[0], true_vector[1], marker="x", color="#d65f00", ms=10, mew=2.0)
    ax.set_xlabel(labels[0], fontsize=12)
    ax.set_ylabel(labels[1], fontsize=12)
    ax.grid(alpha=0.18)
    if summary.get("focused_prior"):
        title = (
            f"Bilby + Dynesty high-SNR local posterior: {summary['n_samples']} samples, "
            f"SNR={summary['snr']:.1f}, {summary['active_bins']} bins, "
            f"$D_L={summary['source']['distance_mpc']:.0f}$ Mpc\n"
            f"{summary.get('prior_description', 'focused prior')}\n"
            f"$\\ln Z_{{\\rm focused}}={summary['log_evidence']:.3f}\\pm"
            f"{summary['log_evidence_err']:.3f}$, "
            f"$\\ln Z_{{\\rm full\\,corrected}}={summary['log_evidence_full_prior']:.3f}$"
        )
    else:
        title = (
            f"Bilby + Dynesty posterior: {summary['n_samples']} samples, "
            f"$\\ln Z={summary['log_evidence']:.3f}\\pm{summary['log_evidence_err']:.3f}$\n"
            f"$D_L={summary['source']['distance_mpc']:.0f}$ Mpc, "
            f"SNR={summary['snr']:.1f}, {summary['active_bins']} bins"
        )
    fig.suptitle(title, y=0.995, fontsize=9.5)

    ax_x.hist(x, bins=50, density=True, color="#4f94bd", alpha=0.85, edgecolor="white")
    ax_x.axvline(true_vector[0], color="#d65f00", lw=1.2, ls="--")
    ax_x.axvline(summary["median_log10_mass"], color="#111111", lw=1.1)
    ax_x.set_ylabel("density")
    ax_x.tick_params(labelbottom=False)
    ax_x.grid(alpha=0.18)

    ax_y.hist(y, bins=50, density=True, color="#4f94bd", alpha=0.85, edgecolor="white", orientation="horizontal")
    ax_y.axhline(true_vector[1], color="#d65f00", lw=1.2, ls="--")
    ax_y.axhline(summary["median_y"], color="#111111", lw=1.1)
    ax_y.set_xlabel("density")
    ax_y.tick_params(labelleft=False)
    ax_y.grid(alpha=0.18)

    fig.savefig(OUT / "07_bilby_posterior.png", dpi=170, facecolor="white", bbox_inches="tight")
    plt.close(fig)


def main() -> None:
    args = parse_args()
    from core.estimation import build_lensing_problem, run_bilby_dynesty
    from core.waveform import BinaryParameters, WaveformGrid, WaveformRequest, generate_waveform

    grid = WaveformGrid(4.0e-4, 2.2e-3, 1.0 / 2.0**18, 2)
    source = generate_waveform(
        WaveformRequest(
            "IMRPhenomD",
            BinaryParameters(3.0e4, 3.0e4, float(args.distance_mpc), math.radians(60.0)),
            grid,
            max_nyquist_factor=16,
        )
    )
    problem = build_lensing_problem(
        "point_mass",
        source,
        true_mass_lens_msun=1.0e8,
        true_y=1.0,
        noise=bool(args.noise),
        noise_seed=int(args.noise_seed),
        frequency_stride=int(args.stride),
    )
    true_log10_mass, true_y = (float(value) for value in problem.true_vector)
    ridge_at_y1 = float(args.ridge_log10_mass_at_y1)
    ridge_slope = float(args.ridge_slope)
    y_low, y_high = float(args.ridge_y_low), float(args.ridge_y_high)
    perpendicular = float(args.ridge_perp_halfwidth)
    if not (y_low < y_high and perpendicular > 0.0):
        raise ValueError("ridge prior bounds must be ordered and positive")
    true_offset = true_log10_mass - (
        ridge_at_y1 + ridge_slope * (true_y - 1.0)
    )
    if not (
        y_low <= true_y <= y_high
        and -perpendicular <= true_offset <= perpendicular
    ):
        raise ValueError(
            "the focused ridge prior does not contain the injection; adjust the "
            "ridge center/slope/width"
        )

    def to_problem(external: np.ndarray) -> np.ndarray:
        u, v = (float(value) for value in external)
        log10_mass = ridge_at_y1 + ridge_slope * (u - 1.0) + v
        return np.asarray([log10_mass, u], dtype=float)

    full_prior_volume = float(
        np.prod(
            [
                parameter.search_high - parameter.search_low
                for parameter in problem.search_parameters
            ]
        )
    )
    band_volume = (y_high - y_low) * (2.0 * perpendicular)
    reparameterization = {
        "names": ("u_y", "v_offset"),
        "priors": {
            "u_y": (y_low, y_high),
            "v_offset": (-perpendicular, perpendicular),
        },
        "to_problem": to_problem,
        "prior_volume_fraction": band_volume / full_prior_volume,
    }
    prior_description = (
        f"focused ridge: $y\\in[{y_low:g},{y_high:g}]$, "
        f"$\\log_{{10}}M_L-[{ridge_at_y1:g}{ridge_slope:+g}(y-1)]"
        f"\\in[-{perpendicular:g},{perpendicular:g}]$"
    )
    print(
        f"bins={problem.frequencies_hz.size} SNR={problem.true_snr():.3f} "
        f"distance={args.distance_mpc} noise={problem.noise_enabled} "
        f"seed={args.seed} nlive={args.nlive} dlogz={args.dlogz} "
        f"sample={args.sample} bound={args.bound} "
        f"prior_volume_fraction={reparameterization['prior_volume_fraction']:.6g} "
        f"prior={prior_description}",
        flush=True,
    )
    started = time.perf_counter()
    result = run_bilby_dynesty(
        problem,
        nlive=int(args.nlive),
        dlogz=float(args.dlogz),
        seed=int(args.seed),
        label="spacegw_lens_guide",
        sampler_kwargs={
            "sample": args.sample,
            "bound": args.bound,
            "check_point": True,
            "check_point_plot": False,
        },
        reparameterization=reparameterization,
    )
    elapsed = time.perf_counter() - started
    samples = np.asarray(result.samples, dtype=float)
    true_vector = problem.true_vector.copy()
    metadata = {
        "generated_utc": datetime.now(timezone.utc).isoformat(),
        "source": {
            "template": problem.source.template,
            "mass1_msun": problem.source.parameters.mass1_msun,
            "mass2_msun": problem.source.parameters.mass2_msun,
            "distance_mpc": problem.source.parameters.distance_mpc,
            "inclination_rad": problem.source.parameters.inclination_rad,
        },
        "lens_kind": problem.lens_kind,
        "true_vector": true_vector.tolist(),
        "true_mass_lens_msun": problem.true_parameters.mass_lens_msun,
        "true_y": problem.true_parameters.source_position_y,
        "noise": bool(problem.noise_enabled),
        "noise_seed": problem.noise_seed,
        "frequency_stride": int(args.stride),
        "active_bins": int(problem.frequencies_hz.size),
        "snr": problem.true_snr(),
        "nlive": int(result.nlive),
        "dlogz": float(result.dlogz),
        "seed": int(result.seed),
        "sample_method": args.sample,
        "bound_method": args.bound,
        "focused_prior": True,
        "reparameterization": {
            "kind": "rotated_ridge",
            "external_names": ["u_y", "v_offset"],
            "u_y_bounds": [y_low, y_high],
            "v_offset_bounds": [-perpendicular, perpendicular],
            "log10_mass_at_y1": ridge_at_y1,
            "slope_dlog10_mass_dy": ridge_slope,
            "mapping": (
                "u=y; log10(M_L)=log10_mass_at_y1+slope*(u-1)+v_offset"
            ),
            "jacobian_abs": 1.0,
        },
        "prior_description": prior_description,
        "prior_note": (
            "local posterior validation; the ridge prior is centered on the PSO "
            "solution of section 7.4 (log10 M_L=8.0, y=1.0). The full-prior "
            "high-SNR run did not converge. The corrected full-prior evidence "
            "assumes this mapped prior region contains all posterior mass; the "
            "posterior quantiles should be checked against the y and v bounds."
        ),
        "prior_volume_fraction": float(result.prior_volume_fraction),
        "log_evidence_correction": float(np.log(result.prior_volume_fraction)),
        "log_evidence_focused_prior": float(result.log_evidence),
        "log_evidence_full_prior": float(result.log_evidence_full_prior),
        "n_samples": int(result.n_samples),
        "elapsed_seconds": float(result.elapsed_seconds),
        "wall_seconds": float(elapsed),
        "log_evidence": float(result.log_evidence),
        "log_evidence_err": float(result.log_evidence_err),
        "log_noise_evidence": float(result.log_noise_evidence),
        "log_bayes_factor": float(result.log_bayes_factor),
        "log_bayes_factor_focused_prior": float(result.log_bayes_factor),
        "log_bayes_factor_full_prior": (
            float(result.log_bayes_factor) + float(np.log(result.prior_volume_fraction))
            if np.isfinite(result.log_bayes_factor)
            else float("nan")
        ),
        "median_search": result.median.tolist(),
        "lower_search": result.lower.tolist(),
        "upper_search": result.upper.tolist(),
        "best_search": result.best_vector.tolist(),
        "posterior_std_search": samples.std(axis=0).tolist(),
        "posterior_quantiles_search": {
            "16": np.quantile(samples, 0.16, axis=0).tolist(),
            "50": np.quantile(samples, 0.50, axis=0).tolist(),
            "84": np.quantile(samples, 0.84, axis=0).tolist(),
        },
        "median_log10_mass": float(np.median(samples[:, 0])),
        "median_y": float(np.median(samples[:, 1])),
    }
    (DATA / "guide_bilby_posterior.json").write_text(
        json.dumps(metadata, indent=2, ensure_ascii=False), encoding="utf-8"
    )
    arrays = {
        "samples": samples,
        "true_vector": true_vector,
    }
    if result.external_samples is not None:
        arrays["external_samples"] = np.asarray(result.external_samples, dtype=float)
    np.savez_compressed(DATA / "guide_bilby_posterior.npz", **arrays)
    posterior_figure(samples, true_vector, metadata)
    print(json.dumps(metadata, indent=2, ensure_ascii=False), flush=True)


if __name__ == "__main__":
    main()
