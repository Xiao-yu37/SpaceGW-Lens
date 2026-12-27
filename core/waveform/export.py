"""JSON/NPZ export helpers for waveform results."""
from __future__ import annotations

import io
import json
from typing import Any

import numpy as np

from .models import WaveformResult


def waveform_metadata_document(result: WaveformResult) -> dict[str, Any]:
    """Return a JSON-serialisable document describing a generated waveform."""
    return {
        "template": result.template,
        "category": result.category,
        "native_domain": result.native_domain,
        "parameters": result.parameters.as_dict(),
        "requested_grid": result.requested_grid.as_dict(),
        "effective_grid": result.grid.as_dict(),
        "summary": result.summary(),
        "warnings": list(result.warnings),
        "metadata": result.metadata,
    }


def waveform_to_npz_bytes(result: WaveformResult) -> bytes:
    """Pack frequency/time arrays and metadata into an in-memory NPZ file."""
    buffer = io.BytesIO()
    metadata_json = json.dumps(
        waveform_metadata_document(result), ensure_ascii=False, indent=2
    )
    np.savez_compressed(
        buffer,
        frequencies_hz=result.frequencies_hz,
        hp_fd=result.hp_fd,
        hc_fd=result.hc_fd,
        times_s=result.times_s,
        hp_td=result.hp_td,
        hc_td=result.hc_td,
        band_mask=result.band_mask,
        metadata_json=np.array(metadata_json),
    )
    return buffer.getvalue()
