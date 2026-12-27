"""Persist a lensing calculation as a self-describing experiment run."""
from __future__ import annotations

import io

import numpy as np

from core.experiments import RunRecord, RunStore

from .base import LensedWaveform


def lensing_metadata_document(lensed: LensedWaveform) -> dict:
    unlensed = lensed.unlensed
    return {
        "lens": {
            "name": lensed.lens_name,
            "parameters": dict(lensed.parameters),
            "diagnostics": dict(lensed.diagnostics),
        },
        "source_waveform": {
            "template": unlensed.template,
            "category": unlensed.category,
            "native_domain": unlensed.native_domain,
            "parameters": unlensed.parameters.as_dict(),
            "requested_grid": unlensed.requested_grid.as_dict(),
            "effective_grid": unlensed.grid.as_dict(),
            "summary": unlensed.summary(),
            "warnings": list(unlensed.warnings),
        },
        "amplification": {
            "frequency_count": int(lensed.amplification.frequencies_hz.size),
            "frequency_min_hz": float(lensed.amplification.frequencies_hz.min()),
            "frequency_max_hz": float(lensed.amplification.frequencies_hz.max()),
            "amplitude_min": float(np.min(lensed.amplification.amplitude)),
            "amplitude_max": float(np.max(lensed.amplification.amplitude)),
        },
    }


def lensing_to_npz_bytes(lensed: LensedWaveform) -> bytes:
    buffer = io.BytesIO()
    unlensed = lensed.unlensed
    np.savez_compressed(
        buffer,
        frequencies_hz=lensed.frequencies_hz,
        times_s=lensed.times_s,
        amplification_frequencies_hz=lensed.amplification.frequencies_hz,
        amplification=lensed.amplification.amplification,
        hp_fd=lensed.hp_fd,
        hc_fd=lensed.hc_fd,
        hp_td=lensed.hp_td,
        hc_td=lensed.hc_td,
        unlensed_hp_fd=unlensed.hp_fd,
        unlensed_hc_fd=unlensed.hc_fd,
        unlensed_hp_td=unlensed.hp_td,
        unlensed_hc_td=unlensed.hc_td,
        band_mask=lensed.band_mask.astype(np.bool_),
    )
    return buffer.getvalue()


def save_lensing_run(
    store: RunStore,
    lensed: LensedWaveform,
    *,
    name: str | None = None,
) -> RunRecord:
    run_name = name or f"{lensed.lens_name} × {lensed.template} 透镜化波形"
    description = (
        f"Wave-optics lensing with {lensed.lens_name} applied to unlensed "
        f"{lensed.template} on the canonical grid."
    )
    config = {
        "lens_name": lensed.lens_name,
        "lens_parameters": dict(lensed.parameters),
        "diagnostics": dict(lensed.diagnostics),
        "source_template": lensed.template,
        "source_parameters": lensed.unlensed.parameters.as_dict(),
        "grid": lensed.grid.as_dict(),
    }
    run = store.create(
        module="lensing",
        name=run_name,
        description=description,
        config=config,
        tags=("lensing", lensed.lens_name, lensed.template),
    )
    try:
        store.set_status(run.run_id, "running")
        store.save_json_artifact(
            run.run_id,
            "lensing.json",
            lensing_metadata_document(lensed),
            kind="json",
            description="Lens model, amplification diagnostics, source metadata and warnings",
        )
        store.save_bytes_artifact(
            run.run_id,
            "lensing.npz",
            lensing_to_npz_bytes(lensed),
            kind="npz",
            description="Unlensed/lensed frequency and time arrays plus complex F(f)",
        )
        return store.set_status(run.run_id, "completed")
    except Exception as exc:
        try:
            store.set_status(run.run_id, "failed", error=f"{type(exc).__name__}: {exc}")
        except Exception:
            pass
        raise
