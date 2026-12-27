"""Waveform catalogue, request/result models and generation services."""
from .catalog import CATEGORY_ORDER, TEMPLATES, WaveformTemplate, status_counts, templates_for_category
from .comparison import (
    ComparisonItem,
    ComparisonResult,
    PhaseAlignment,
    common_active_frequencies,
    compare_templates,
    comparison_metrics,
    phase_alignment,
)
from .export import waveform_metadata_document, waveform_to_npz_bytes
from .generator import generate_waveform, validate_request
from .physics import f_isco_hz, newtonian_time_to_merger_s
from .records import save_waveform_run
from .models import (
    BinaryParameters,
    WaveformError,
    WaveformGenerationError,
    WaveformGrid,
    WaveformRequest,
    WaveformResult,
    WaveformSamplingError,
    WaveformUnavailableError,
    WaveformValidationError,
)

__all__ = [
    "BinaryParameters",
    "CATEGORY_ORDER",
    "ComparisonItem",
    "ComparisonResult",
    "PhaseAlignment",
    "TEMPLATES",
    "WaveformError",
    "WaveformGenerationError",
    "WaveformGrid",
    "WaveformRequest",
    "WaveformResult",
    "WaveformSamplingError",
    "WaveformTemplate",
    "WaveformUnavailableError",
    "WaveformValidationError",
    "common_active_frequencies",
    "compare_templates",
    "comparison_metrics",
    "generate_waveform",
    "f_isco_hz",
    "newtonian_time_to_merger_s",
    "phase_alignment",
    "save_waveform_run",
    "status_counts",
    "templates_for_category",
    "validate_request",
    "waveform_metadata_document",
    "waveform_to_npz_bytes",
]
