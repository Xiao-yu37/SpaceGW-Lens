"""Generate the real lens, scan and detector figures used by the system guide.

Run from the repository root:
    PYTHONPATH=. .venv/bin/python scripts/guide_experiments.py

All numbers come from the same ``core`` functions as the Streamlit pages.  The
script never substitutes synthetic placeholder curves.
"""
from __future__ import annotations

import json
import math
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np

from core.analysis import snr_for_detector
from core.detector import compute_detector_psd
from core.examples import _demo_source
from core.lens import (
    PointMassLens,
    PointMassLensParameters,
    SISLens,
    SISLensParameters,
)
from core.waveform import WaveformGrid
from core.waveform.transform import centered_time_series

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "docs" / "images" / "guide"
DATA = ROOT / "docs" / "data"
OUT.mkdir(parents=True, exist_ok=True)
DATA.mkdir(parents=True, exist_ok=True)

UNLENSED = "#2c7fb8"
LENSED = "#d95f0e"
POINT_MASS = PointMassLens()
SIS = SISLens()
SOURCE = _demo_source()
LENS_MASS = 1.0e8
POINT_Y = 1.0
SIS_SIGMA = 20.0
SIS_Y = 0.5


def point_parameters(y: float = POINT_Y) -> PointMassLensParameters:
    return PointMassLensParameters(
        mass_lens_msun=LENS_MASS, source_position_y=y, z_lens=0.0
    )


def sis_parameters(sigma_v: float = SIS_SIGMA, y: float = SIS_Y) -> SISLensParameters:
    return SISLensParameters(
        sigma_v_kms=sigma_v,
        source_position_y=y,
        z_lens=0.0,
        d_l_mpc=1000.0,
        d_s_mpc=2000.0,
        d_ls_mpc=1000.0,
    )


def lens_result(model, parameters):
    return model.apply(SOURCE, parameters)


def amplitude_metrics(lensed) -> dict[str, float]:
    response = lensed.amplification
    values = np.abs(response.amplification)
    return {
        "min_abs_amplification": float(np.min(values)),
        "max_abs_amplification": float(np.max(values)),
        "mean_abs_amplification": float(np.mean(values)),
    }


def snr(lensed, detector: str = "lisa") -> dict[str, float]:
    lensed_snr = snr_for_detector(lensed, detector, mode="plus")
    unlensed_snr = snr_for_detector(SOURCE, detector, mode="plus")
    return {
        "lensed": float(lensed_snr.snr),
        "unlensed": float(unlensed_snr.snr),
        "ratio": float(lensed_snr.snr / unlensed_snr.snr),
        "bins": int(lensed_snr.frequency_count),
    }


def save(fig, name: str) -> None:
    fig.tight_layout()
    fig.savefig(OUT / name, dpi=160, facecolor="white", bbox_inches="tight")
    plt.close(fig)
    print("saved", name)


def plot_point_mass() -> dict:
    lensed = lens_result(POINT_MASS, point_parameters())
    response = lensed.amplification
    frequency, hp_lensed, _ = lensed.active_band()
    source_frequency, hp_unlensed, _ = SOURCE.active_band()
    metrics = amplitude_metrics(lensed)
    mu_plus, mu_minus = POINT_MASS.magnifications(point_parameters())
    metrics.update(
        {
            "model": "point_mass",
            "mass_lens_msun": LENS_MASS,
            "y": POINT_Y,
            "n_freq": int(frequency.size),
            "f_min_hz": float(frequency[0]),
            "f_max_hz": float(frequency[-1]),
            "mu_plus": float(mu_plus),
            "mu_minus": float(mu_minus),
            "time_delay_s": float(PointMassLens.time_delay_seconds(point_parameters())),
            "snr": snr(lensed),
        }
    )
    fig, ax = plt.subplots(figsize=(9.2, 4.4), facecolor="white")
    ax.loglog(frequency, np.abs(hp_unlensed), color=UNLENSED, lw=1.2, ls="--", label="unlensed |h+|")
    ax.loglog(frequency, np.abs(hp_lensed), color=LENSED, lw=1.3, label="lensed |F h+|")
    ax.set_xlabel("Frequency [Hz]")
    ax.set_ylabel("|h+(f)|")
    ax.set_title("Point-mass lens: lensed vs unlensed frequency amplitude")
    ax.grid(True, which="both", alpha=0.18)
    ax.legend(frameon=False, fontsize=8)
    save(fig, "03_lensed_frequency.png")

    times_s, hp_s, _ = centered_time_series(SOURCE.times_s, SOURCE.hp_td, SOURCE.hc_td, merger_time_s=0.0)
    times_l, hp_l, _ = centered_time_series(lensed.times_s, lensed.hp_td, lensed.hc_td, merger_time_s=0.0)
    win = (times_s >= -2000.0) & (times_s <= 6000.0)
    fig, ax = plt.subplots(figsize=(9.2, 4.2), facecolor="white")
    ax.plot(times_s[win], hp_s[win], color=UNLENSED, lw=1.0, ls="--", label="unlensed h+")
    ax.plot(times_l[win], hp_l[win], color=LENSED, lw=1.0, alpha=0.9, label="lensed h+")
    ax.set_xlabel("Time [s] (display centered on merger)")
    ax.set_ylabel("Strain")
    ax.set_title("Point-mass lens: time-domain comparison, two-image delay ~4099 s")
    ax.grid(True, alpha=0.2)
    ax.legend(frameon=False, fontsize=8)
    save(fig, "03_lensed_time.png")
    return metrics


def plot_sis() -> dict:
    parameters = sis_parameters()
    lensed = lens_result(SIS, parameters)
    response = lensed.amplification
    frequencies = np.asarray(response.frequencies_hz)
    metrics = amplitude_metrics(lensed)
    mu_plus, mu_minus = SIS.magnifications(parameters)
    digits = SIS.timing_diagnostics(parameters, SOURCE.grid.delta_f_hz)
    metrics.update(
        {
            "model": "sis",
            "sigma_v_kms": SIS_SIGMA,
            "y": SIS_Y,
            "d_l_mpc": 1000.0,
            "d_s_mpc": 2000.0,
            "d_ls_mpc": 1000.0,
            "n_freq": int(frequencies.size),
            "f_min_hz": float(frequencies[0]),
            "f_max_hz": float(frequencies[-1]),
            "mu_plus": float(mu_plus),
            "mu_minus": float(mu_minus),
            "time_delay_s": float(digits["sis_time_delay_seconds"] or 0.0),
            "time_scale_s": float(digits["sis_time_scale_seconds"]),
            "zero_time_delay": bool(digits["sis_time_delay_seconds"] is None),
            "snr": snr(lensed),
        }
    )
    fig, (ax_amp, ax_phase) = plt.subplots(2, 1, figsize=(9.2, 6.0), facecolor="white")
    ax_amp.semilogx(frequencies, np.abs(response.amplification), color=LENSED, lw=1.2)
    ax_amp.set_ylabel("|F(f)|")
    ax_amp.set_title("SIS lens amplification: amplitude and phase")
    ax_phase.semilogx(frequencies, np.unwrap(np.angle(response.amplification)), color=UNLENSED, lw=1.1)
    ax_phase.set_xlabel("Frequency [Hz]")
    ax_phase.set_ylabel("arg F [rad]")
    for axis in (ax_amp, ax_phase):
        axis.grid(True, which="both", alpha=0.18)
    save(fig, "03_sis_result.png")

    times_s, hp_s, _ = centered_time_series(SOURCE.times_s, SOURCE.hp_td, SOURCE.hc_td, merger_time_s=0.0)
    times_l, hp_l, _ = centered_time_series(lensed.times_s, lensed.hp_td, lensed.hc_td, merger_time_s=0.0)
    win = (times_s >= -1000.0) & (times_s <= 1000.0)
    fig, ax = plt.subplots(figsize=(9.2, 4.2), facecolor="white")
    ax.plot(times_s[win], hp_s[win], color=UNLENSED, lw=1.0, ls="--", label="unlensed h+")
    ax.plot(times_l[win], hp_l[win], color=LENSED, lw=1.0, alpha=0.9, label="lensed h+")
    ax.set_xlabel("Time [s] (display centered on merger)")
    ax.set_ylabel("Strain")
    ax.set_title("SIS lens: time-domain comparison")
    ax.grid(True, alpha=0.2)
    ax.legend(frameon=False, fontsize=8)
    save(fig, "03_sis_time.png")
    return metrics


def scan_point_mass() -> dict:
    rows = []
    curves = {}
    for y in (0.2, 0.5, 1.0, 2.0, 5.0):
        lensed = lens_result(POINT_MASS, point_parameters(y))
        response = lensed.amplification
        values = np.abs(response.amplification)
        rows.append(
            {
                "y": y,
                "min_abs": float(np.min(values)),
                "max_abs": float(np.max(values)),
                "mean_abs": float(np.mean(values)),
                "snr": snr(lensed)["lensed"],
            }
        )
        curves[y] = (np.asarray(response.frequencies_hz), values)
    fig, (ax_f, ax_s) = plt.subplots(1, 2, figsize=(12.4, 4.8), facecolor="white")
    for color, (y, (freqs, values)) in zip(plt.cm.viridis(np.linspace(0.1, 0.85, len(curves))), curves.items()):
        ax_f.semilogx(freqs, values, lw=1.1, color=color, label=f"y={y:g}")
    ax_f.set_xlabel("Frequency [Hz]")
    ax_f.set_ylabel("|F(f)|")
    ax_f.set_title("Point-mass |F(f)| for different source positions")
    ax_f.grid(True, which="both", alpha=0.18)
    ax_f.legend(frameon=False, fontsize=8, ncol=2)
    ys = [row["y"] for row in rows]
    snrs = [row["snr"] for row in rows]
    ax_s.plot(ys, snrs, marker="o", color=LENSED)
    ax_s.set_xlabel("Source position y")
    ax_s.set_ylabel("Lensed LISA SNR")
    ax_s.set_title("Lensed SNR versus y")
    ax_s.grid(True, alpha=0.2)
    save(fig, "06_scan_y.png")

    masses = (1.0e7, 1.0e8, 1.0e9)
    mass_rows = []
    mass_curves = {}
    for mass in masses:
        parameters = PointMassLensParameters(mass_lens_msun=mass, source_position_y=POINT_Y, z_lens=0.0)
        lensed = lens_result(POINT_MASS, parameters)
        response = lensed.amplification
        values = np.abs(response.amplification)
        mass_rows.append(
            {
                "mass_lens_msun": mass,
                "min_abs": float(np.min(values)),
                "max_abs": float(np.max(values)),
                "mean_abs": float(np.mean(values)),
                "snr": snr(lensed)["lensed"],
            }
        )
        mass_curves[mass] = (np.asarray(response.frequencies_hz), values)
    fig, (ax_f, ax_s) = plt.subplots(1, 2, figsize=(12.4, 4.8), facecolor="white")
    for color, (mass, (freqs, values)) in zip(plt.cm.plasma(np.linspace(0.15, 0.8, len(mass_curves))), mass_curves.items()):
        ax_f.semilogx(freqs, values, lw=1.1, color=color, label=f"M_L={mass:.0e} M_sun")
    ax_f.set_xlabel("Frequency [Hz]")
    ax_f.set_ylabel("|F(f)|")
    ax_f.set_title("Point-mass |F(f)| for different lens masses")
    ax_f.grid(True, which="both", alpha=0.18)
    ax_f.legend(frameon=False, fontsize=8)
    ax_s.plot([row["mass_lens_msun"] for row in mass_rows], [row["snr"] for row in mass_rows], marker="o", color=LENSED)
    ax_s.set_xscale("log")
    ax_s.set_xlabel("Lens mass M_L [M_sun]")
    ax_s.set_ylabel("Lensed LISA SNR")
    ax_s.set_title("Lensed SNR versus M_L")
    ax_s.grid(True, alpha=0.2)
    save(fig, "06_scan_mass.png")

    sigmas = (10.0, 20.0, 50.0, 100.0)
    sigma_rows = []
    sigma_curves = {}
    for sigma in sigmas:
        lensed = lens_result(SIS, sis_parameters(sigma_v=sigma))
        response = lensed.amplification
        values = np.abs(response.amplification)
        sigma_rows.append(
            {
                "sigma_v_kms": sigma,
                "min_abs": float(np.min(values)),
                "max_abs": float(np.max(values)),
                "mean_abs": float(np.mean(values)),
                "snr": snr(lensed)["lensed"],
            }
        )
        sigma_curves[sigma] = (np.asarray(response.frequencies_hz), values)
    fig, (ax_f, ax_s) = plt.subplots(1, 2, figsize=(12.4, 4.8), facecolor="white")
    for color, (sigma, (freqs, values)) in zip(plt.cm.cividis(np.linspace(0.1, 0.85, len(sigma_curves))), sigma_curves.items()):
        ax_f.semilogx(freqs, values, lw=1.1, color=color, label=f"sigma_v={sigma:g} km/s")
    ax_f.set_xlabel("Frequency [Hz]")
    ax_f.set_ylabel("|F(f)|")
    ax_f.set_title("SIS |F(f)| for different velocity dispersions")
    ax_f.grid(True, which="both", alpha=0.18)
    ax_f.legend(frameon=False, fontsize=8)
    ax_s.plot([row["sigma_v_kms"] for row in sigma_rows], [row["snr"] for row in sigma_rows], marker="o", color=LENSED)
    ax_s.set_xscale("log")
    ax_s.set_xlabel("SIS velocity dispersion sigma_v [km/s]")
    ax_s.set_ylabel("Lensed LISA SNR")
    ax_s.set_title("Lensed SNR versus sigma_v")
    ax_s.grid(True, alpha=0.2)
    save(fig, "06_scan_sigma.png")
    return {"y": rows, "mass": mass_rows, "sigma": sigma_rows}


def detector_section() -> dict:
    lensed = lens_result(POINT_MASS, point_parameters())
    rows = []
    for key in ("lisa", "taiji", "tianqin"):
        current = snr(lensed, key)
        psd = compute_detector_psd(key, WaveformGrid(1.0e-4, 0.1, 1.0e-5, 2))
        mask = psd.frequencies_hz >= 1.0e-4
        asd = np.sqrt(np.maximum(psd.psd[mask], 1e-300))
        index = int(np.argmin(asd))
        rows.append(
            {
                "detector": key,
                "arm_length_m": float(psd.parameters["arm_length_m"]),
                "min_asd": float(asd[index]),
                "most_sensitive_hz": float(psd.frequencies_hz[mask][index]),
                **current,
            }
        )
    fig, ax = plt.subplots(figsize=(7.2, 4.4), facecolor="white")
    labels = [row["detector"].upper() for row in rows]
    x = np.arange(len(rows))
    width = 0.36
    ax.bar(x - width / 2, [row["unlensed"] for row in rows], width, color=UNLENSED, label="unlensed")
    ax.bar(x + width / 2, [row["lensed"] for row in rows], width, color=LENSED, label="lensed")
    ax.set_xticks(x, labels)
    ax.set_ylabel("SNR")
    ax.set_title("Same lensed source in LISA / Taiji / TianQin (effective PSDs)")
    ax.legend(frameon=False, fontsize=8)
    ax.grid(True, axis="y", alpha=0.2)
    save(fig, "08_detector_snr.png")

    baseline = snr_for_detector(lensed, "custom", mode="plus", arm_length_m=2.5e9, acc_noise_level=3.0e-15, oms_noise_level=15.0e-12)
    improved = snr_for_detector(lensed, "custom", mode="plus", arm_length_m=3.0e9, acc_noise_level=1.5e-15, oms_noise_level=8.0e-12)
    custom = {
        "baseline": {"snr": float(baseline.snr), "arm_length_m": 2.5e9, "acc_noise_level": 3.0e-15, "oms_noise_level": 15.0e-12},
        "improved": {"snr": float(improved.snr), "arm_length_m": 3.0e9, "acc_noise_level": 1.5e-15, "oms_noise_level": 8.0e-12},
    }
    fig, ax = plt.subplots(figsize=(7.2, 4.2), facecolor="white")
    ax.bar(["custom baseline", "custom improved"], [baseline.snr, improved.snr], color=[UNLENSED, LENSED])
    ax.set_ylabel("Lensed SNR")
    ax.set_title("Custom effective PSD: arm length and noise level comparison")
    ax.grid(True, axis="y", alpha=0.2)
    save(fig, "08_custom_detector.png")
    return {"detectors": rows, "custom": custom}


def main() -> None:
    payload = {
        "point_mass": plot_point_mass(),
        "sis": plot_sis(),
        "scans": scan_point_mass(),
        "detectors": detector_section(),
        "source": {
            "template": SOURCE.template,
            "mass1_msun": SOURCE.parameters.mass1_msun,
            "mass2_msun": SOURCE.parameters.mass2_msun,
            "distance_mpc": SOURCE.parameters.distance_mpc,
            "f_lower_hz": SOURCE.grid.f_lower_hz,
            "f_final_hz": SOURCE.grid.f_final_hz,
            "n_freq_band": int(np.count_nonzero(SOURCE.band_mask)),
        },
    }
    (DATA / "guide_lens_scans.json").write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps(payload["detectors"], ensure_ascii=False, indent=2))
    print(json.dumps(payload["point_mass"], ensure_ascii=False, indent=2))
    print(json.dumps(payload["sis"], ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
