"""Shared Streamlit session-state keys and downstream invalidation helpers.

Only session values are cleared.  Saved experiment records on disk are never
touched.  These helpers make the page-level data flow explicit: a new
waveform invalidates lensing and everything downstream; a new lensing result
invalidates analysis and parameter estimation; a changed analysis detector or
polarization invalidates the stored SNR/scan payload.
"""
from __future__ import annotations

import streamlit as st

WAVEFORM_RESULT_KEY = "waveform_last_result"
WAVEFORM_BAND_POLICY_KEY = "waveform_band_policy"
WAVEFORM_BAND_POLICY_VERSION = 2
LENSING_RESULT_KEY = "lensing_last_result"
ANALYSIS_SNR_KEY = "analysis_last_snr"
ANALYSIS_SCAN_KEY = "analysis_last_scan"
ESTIMATION_RESULT_KEY = "estimation_last_result"

_DOWNSTREAM_OF_WAVEFORM = (
    "lensing_last_result",
    "lensing_saved_run_id",
    "analysis_last_snr",
    "analysis_last_scan",
    "analysis_scan_result",
    "estimation_last_result",
    "estimation_saved_run_id",
)

_DOWNSTREAM_OF_LENSING = (
    "analysis_last_snr",
    "analysis_last_scan",
    "analysis_scan_result",
    "estimation_last_result",
    "estimation_saved_run_id",
)


def invalidate_after_waveform() -> None:
    """Clear results that depend on the last generated unlensed waveform."""
    for key in _DOWNSTREAM_OF_WAVEFORM:
        st.session_state.pop(key, None)


def invalidate_after_lensing() -> None:
    """Clear SNR, scan and estimation results that depend on the last lensed waveform."""
    for key in _DOWNSTREAM_OF_LENSING:
        st.session_state.pop(key, None)


def invalidate_analysis_results() -> None:
    """Clear stored analysis payloads (detector or polarization changed)."""
    for key in ("analysis_last_snr", "analysis_last_scan", "analysis_scan_result"):
        st.session_state.pop(key, None)


def invalidate_lens_and_downstream() -> None:
    """Clear the current lens result after a lens-model selection change."""
    st.session_state.pop("lensing_last_result", None)
    st.session_state.pop("lensing_saved_run_id", None)
    invalidate_after_lensing()


def invalidate_estimation_result() -> None:
    """Mark the current estimation payload stale by removing it from session state."""
    st.session_state.pop("estimation_last_result", None)
    st.session_state.pop("estimation_saved_run_id", None)
