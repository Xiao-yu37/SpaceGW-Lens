"""Generate real single-template and multi-template waveform comparison figures.

Run from the repository root:
    PYTHONPATH=. .venv/bin/python scripts/guide_waveform_compare.py
"""
from __future__ import annotations

import json
import math
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np

from core.waveform import BinaryParameters, WaveformGrid, WaveformRequest, compare_templates
from core.waveform.comparison import comparison_metrics, phase_alignment
from core.waveform.transform import centered_time_series

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "docs" / "images" / "guide"
DATA = ROOT / "docs" / "data"
OUT.mkdir(parents=True, exist_ok=True)
DATA.mkdir(parents=True, exist_ok=True)

COLORS = {
    "TaylorF2": "#2c7fb8",
    "IMRPhenomD": "#d95f0e",
    "IMRPhenomXAS": "#1f8a70",
}
TEMLATES = ("TaylorF2", "IMRPhenomD", "IMRPhenomXAS")
BASE_REQUEST = WaveformRequest(
    "IMRPhenomD",
    BinaryParameters(1.0e6, 1.0e6, 6608.0, math.radians(60.0)),
    WaveformGrid(4.0e-4, 8.8e-3, 1.0 / 2.0**18, 2),
    allow_adaptive_sampling=True,
    max_nyquist_factor=16,
)

comparison = compare_templates(BASE_REQUEST, TEMLATES)
results = {item.template: item.result for item in comparison.items if item.ok}
main = results["IMRPhenomD"]
freqs, hp_main, _ = main.active_band()
phase_main = np.unwrap(np.angle(hp_main))
phase_main = phase_main - phase_main[0]

# Single-template time, frequency and phase.
times, hp_td, _ = centered_time_series(main.times_s, main.hp_td, main.hc_td, merger_time_s=0.0)
mask = (times >= -5000.0) & (times <= 1000.0)
fig, ax = plt.subplots(figsize=(9.2, 4.3), facecolor="white")
ax.plot(times[mask], hp_td[mask], color=COLORS["IMRPhenomD"], lw=1.1)
ax.set_xlabel("Time [s] (display centered on merger)")
ax.set_ylabel("Strain h+")
ax.set_title("IMRPhenomD | 1e6+1e6 Msun | merger/ringdown display window")
ax.grid(True, alpha=0.2)
fig.savefig(OUT / "04_waveform_time.png", dpi=160, facecolor="white", bbox_inches="tight")
plt.close(fig)

fig, ax = plt.subplots(figsize=(9.2, 4.3), facecolor="white")
ax.loglog(freqs, np.abs(hp_main), color=COLORS["IMRPhenomD"], lw=1.2)
ax.set_xlabel("Frequency [Hz]")
ax.set_ylabel("|h+(f)|")
ax.set_title("IMRPhenomD | frequency-domain amplitude")
ax.grid(True, which="both", alpha=0.18)
fig.savefig(OUT / "04_waveform_freq.png", dpi=160, facecolor="white", bbox_inches="tight")
plt.close(fig)

fig, ax = plt.subplots(figsize=(9.2, 4.3), facecolor="white")
ax.semilogx(freqs, phase_main, color=COLORS["IMRPhenomD"], lw=1.2)
ax.set_xlabel("Frequency [Hz]")
ax.set_ylabel("phase [rad]")
ax.set_title("IMRPhenomD | frequency-domain phase")
ax.grid(True, which="both", alpha=0.18)
fig.savefig(OUT / "04_waveform_phase.png", dpi=160, facecolor="white", bbox_inches="tight")
plt.close(fig)

# Multi-template frequency amplitude, aligned phase and time.
fig, ax = plt.subplots(figsize=(9.2, 4.8), facecolor="white")
for name in TEMLATES:
    result = results.get(name)
    if result is None:
        continue
    f, hp, _ = result.active_band()
    ax.loglog(f, np.abs(hp), color=COLORS[name], lw=1.2, label=name)
ax.set_xlabel("Frequency [Hz]")
ax.set_ylabel("|h+(f)|")
ax.set_title("Same source and grid: frequency-domain amplitude comparison")
ax.grid(True, which="both", alpha=0.18)
ax.legend(frameon=False, fontsize=8)
fig.savefig(OUT / "04_multitemplate_freq.png", dpi=160, facecolor="white", bbox_inches="tight")
plt.close(fig)

fig, (ax_phase, ax_diff) = plt.subplots(1, 2, figsize=(12.4, 4.8), facecolor="white")
reference_alignment = phase_alignment(freqs, hp_main)
for name in TEMLATES:
    result = results.get(name)
    if result is None:
        continue
    f, hp, _ = result.active_band()
    aligned = phase_alignment(f, hp)
    ax_phase.semilogx(f, aligned.phase_rad, color=COLORS[name], lw=1.1, label=name)
    if name != "IMRPhenomD":
        ax_diff.semilogx(f, aligned.phase_rad - reference_alignment.phase_rad, color=COLORS[name], lw=1.1, label=f"{name} - IMRPhenomD")
ax_phase.set_xlabel("Frequency [Hz]")
ax_phase.set_ylabel("aligned phase [rad]")
ax_phase.set_title("Phase and group delay aligned at a common reference")
ax_phase.grid(True, which="both", alpha=0.18)
ax_phase.legend(frameon=False, fontsize=8)
ax_diff.set_xlabel("Frequency [Hz]")
ax_diff.set_ylabel("phase difference [rad]")
ax_diff.set_title("Phase difference after alignment")
ax_diff.grid(True, which="both", alpha=0.18)
ax_diff.legend(frameon=False, fontsize=8)
fig.tight_layout()
fig.savefig(OUT / "04_multitemplate_phase.png", dpi=160, facecolor="white", bbox_inches="tight")
plt.close(fig)

fig, ax = plt.subplots(figsize=(9.2, 4.8), facecolor="white")
for name in TEMLATES:
    result = results.get(name)
    if result is None:
        continue
    t, hp, _ = centered_time_series(result.times_s, result.hp_td, result.hc_td, merger_time_s=0.0)
    window = (t >= -5000.0) & (t <= 1000.0)
    ax.plot(t[window], hp[window], color=COLORS[name], lw=1.0, label=name)
ax.set_xlabel("Time [s] (display centered on merger)")
ax.set_ylabel("Strain h+")
ax.set_title("Multi-template time-domain comparison")
ax.grid(True, alpha=0.2)
ax.legend(frameon=False, fontsize=8)
fig.savefig(OUT / "04_multitemplate_time.png", dpi=160, facecolor="white", bbox_inches="tight")
plt.close(fig)

metrics = {}
for name in TEMLATES:
    result = results.get(name)
    if result is None:
        continue
    item = next(item for item in comparison.items if item.template == name)
    entry = {
        "status": item.status,
        "error": item.error,
        "warnings": list(result.warnings),
        "f_final_hz": float(result.requested_grid.f_final_hz),
        "n_freq_band": int(np.count_nonzero(result.band_mask)),
    }
    if name != "IMRPhenomD":
        entry.update(comparison_metrics(main, result))
    metrics[name] = entry
payload = {
    "source": "IMRPhenomD 1e6+1e6 Msun, D_L=6608 Mpc, f_lower=4e-4, f_final=8.8e-3, delta_f=1/2^18",
    "elapsed_seconds": comparison.elapsed_seconds,
    "metrics": metrics,
    "items": [
        {"template": item.template, "status": item.status, "error": item.error}
        for item in comparison.items
    ],
}
(DATA / "guide_waveform_compare.json").write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
print(json.dumps(payload, ensure_ascii=False, indent=2))
