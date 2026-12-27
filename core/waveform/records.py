"""Persist a generated waveform and its metadata as an experiment run."""
from __future__ import annotations

from core.experiments import RunRecord, RunStore

from .export import waveform_metadata_document, waveform_to_npz_bytes
from .models import WaveformResult


def save_waveform_run(
    store: RunStore,
    result: WaveformResult,
    *,
    name: str | None = None,
) -> RunRecord:
    """Create a real run directory with JSON metadata and an NPZ waveform."""
    run_name = name or f"{result.template} 波形生成"
    description = (
        f"{result.template} ({result.category}, native {result.native_domain}) "
        "generated with PyCBC/LALSuite."
    )
    config = {
        "template": result.template,
        "category": result.category,
        "native_domain": result.native_domain,
        "parameters": result.parameters.as_dict(),
        "requested_grid": result.requested_grid.as_dict(),
        "effective_grid": result.grid.as_dict(),
        "summary": result.summary(),
        "warnings": list(result.warnings),
    }
    run = store.create(
        module="waveform",
        name=run_name,
        description=description,
        config=config,
        tags=("phase2", "waveform", result.template, result.native_domain),
    )
    try:
        store.set_status(run.run_id, "running")
        store.save_json_artifact(
            run.run_id,
            "waveform.json",
            waveform_metadata_document(result),
            kind="json",
            description="Waveform request, grid, metadata and warnings",
        )
        store.save_bytes_artifact(
            run.run_id,
            "waveform.npz",
            waveform_to_npz_bytes(result),
            kind="npz",
            description="Frequency- and time-domain PyCBC waveform arrays",
        )
        return store.set_status(run.run_id, "completed")
    except Exception as exc:
        try:
            store.set_status(run.run_id, "failed", error=f"{type(exc).__name__}: {exc}")
        except Exception:
            pass
        raise
