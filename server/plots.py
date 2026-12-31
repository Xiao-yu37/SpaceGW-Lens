"""Mobile-friendly real-result plots for the WeChat Mini Program API."""
from __future__ import annotations

import base64
import io

import matplotlib.pyplot as plt
import numpy as np

from core.detector import compute_detector_psd

TEAL = "#0F766E"
ORANGE = "#D97706"
BLUE = "#2563EB"
GRID = "#E5EAF2"
TEXT = "#17243A"
MUTED = "#5B6B82"


def _style_axes(ax, *, xlabel: str, ylabel: str, title: str, logx: bool = False, logy: bool = False) -> None:
    ax.set_facecolor("white")
    ax.grid(True, which="major", color=GRID, linewidth=0.7, alpha=0.9)
    ax.set_axisbelow(True)
    for side in ("top", "right"):
        ax.spines[side].set_visible(False)
    for side in ("left", "bottom"):
        ax.spines[side].set_color("#C8D2E0")
    ax.tick_params(colors=MUTED, labelsize=8)
    ax.set_xlabel(xlabel, color=MUTED, fontsize=9)
    ax.set_ylabel(ylabel, color=MUTED, fontsize=9)
    ax.set_title(title, color=TEXT, fontsize=10.5, loc="left", pad=10)
    if logx:
        ax.set_xscale("log")
    if logy:
        ax.set_yscale("log")


def _save(fig) -> str:
    buffer = io.BytesIO()
    fig.savefig(buffer, format="png", dpi=130, facecolor="white", bbox_inches="tight")
    plt.close(fig)
    return "data:image/png;base64," + base64.b64encode(buffer.getvalue()).decode("ascii")


def waveform_png(result) -> str:
    """Time-domain merger zoom plus active-band amplitude."""
    fig, (ax_time, ax_freq) = plt.subplots(2, 1, figsize=(9.2, 6.4))
    fig.patch.set_facecolor("white")

    from core.waveform.transform import centered_time_series

    times, hp_td, hc_td = centered_time_series(
        result.times_s, result.hp_td, result.hc_td, merger_time_s=0.0
    )
    mask = (times >= -5000.0) & (times <= 1000.0)
    ax_time.plot(times[mask], hp_td[mask], color=TEAL, linewidth=1.0, label="h+")
    ax_time.plot(times[mask], hc_td[mask], color=ORANGE, linewidth=0.8, linestyle="--", label="hx")
    _style_axes(
        ax_time,
        xlabel="Time [s]",
        ylabel="Strain",
        title=f"{result.template} | merger + ringdown window (display centered)",
    )
    ax_time.legend(frameon=False, fontsize=8, loc="upper left")

    frequencies, hp, hc = result.active_band()
    ax_freq.plot(frequencies, np.abs(hp), color=TEAL, linewidth=1.1, label="|h+|")
    ax_freq.plot(frequencies, np.abs(hc), color=ORANGE, linewidth=1.0, linestyle="--", label="|hx|")
    _style_axes(
        ax_freq,
        xlabel="Frequency [Hz]",
        ylabel="|h(f)|",
        title=f"Frequency-domain amplitude | {result.active_sample_count} bins",
        logx=True,
        logy=True,
    )
    ax_freq.legend(frameon=False, fontsize=8, loc="upper right")
    fig.tight_layout()
    return _save(fig)


def lens_png(lensed, response) -> str:
    """Wave-optics amplification amplitude and phase."""
    frequencies = np.asarray(response.frequencies_hz, dtype=float)
    amplitude = np.abs(response.amplification)
    phase = np.unwrap(np.angle(response.amplification))
    fig, (ax_amp, ax_phase) = plt.subplots(2, 1, figsize=(9.2, 6.0))
    fig.patch.set_facecolor("white")
    ax_amp.plot(frequencies, amplitude, color=TEAL, linewidth=1.2)
    _style_axes(
        ax_amp,
        xlabel="Frequency [Hz]",
        ylabel="|F(f)|",
        title=f"{lensed.lens_name} amplification | amplitude",
        logx=True,
    )
    ax_phase.plot(frequencies, phase, color=ORANGE, linewidth=1.1)
    _style_axes(
        ax_phase,
        xlabel="Frequency [Hz]",
        ylabel="arg F [rad]",
        title="Amplification phase",
        logx=True,
    )
    fig.tight_layout()
    return _save(fig)


def snr_png(lensed, detector_key: str, mode: str) -> str:
    """Cumulative PSD-weighted SNR, lensed versus unlensed."""
    psd_result = compute_detector_psd(detector_key, lensed.grid, tdi="sky-averaged")
    frequencies, hp, hc = lensed.active_band()
    unlensed_f, hp0, hc0 = lensed.unlensed.active_band()
    psd_active = np.asarray(psd_result.psd, dtype=float)[lensed.band_mask]
    delta_f = lensed.grid.delta_f_hz
    power = np.abs(hp) ** 2
    power0 = np.abs(hp0) ** 2
    if mode == "both":
        power = power + np.abs(hc) ** 2
        power0 = power0 + np.abs(hc0) ** 2
    cumulative = np.sqrt(np.cumsum(4.0 * power / psd_active) * delta_f)
    cumulative0 = np.sqrt(np.cumsum(4.0 * power0 / psd_active) * delta_f)
    fig, ax = plt.subplots(figsize=(9.2, 4.6))
    fig.patch.set_facecolor("white")
    ax.plot(frequencies, cumulative0, color=BLUE, linewidth=1.2, linestyle="--", label="unlensed")
    ax.plot(frequencies, cumulative, color=ORANGE, linewidth=1.5, label="lensed")
    _style_axes(
        ax,
        xlabel="Frequency [Hz]",
        ylabel="Cumulative SNR",
        title=f"Cumulative SNR | {psd_result.label} | {mode}",
    )
    ax.legend(frameon=False, fontsize=8, loc="upper left")
    fig.tight_layout()
    return _save(fig)


def pso_png(history, best_objective: float) -> str:
    """PSO best-objective convergence history."""
    values = np.asarray(history, dtype=float)
    fig, ax = plt.subplots(figsize=(9.2, 4.0))
    fig.patch.set_facecolor("white")
    ax.plot(np.arange(values.size), values, color=TEAL, linewidth=1.5, marker="o", markersize=2.5)
    _style_axes(
        ax,
        xlabel="Iteration",
        ylabel="Best objective",
        title=f"PSO convergence | best = {best_objective:.4g}",
    )
    fig.tight_layout()
    return _save(fig)
