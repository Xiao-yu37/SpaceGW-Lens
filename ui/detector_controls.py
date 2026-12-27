"""Shared controls and session metadata for the custom effective detector."""
from __future__ import annotations

import streamlit as st

CUSTOM_KEYS = ("det_arm", "det_acc", "det_oms")
DEFAULT_CUSTOM = {
    "arm_length_m": 2.5e9,
    "acc_noise_level": 3.0e-15,
    "oms_noise_level": 15.0e-12,
}


def last_detector_choice(default: str = "lisa") -> str:
    """Return the detector most recently selected on the detector page."""
    value = st.session_state.get("detector_choice", default)
    return value if value in {"lisa", "taiji", "tianqin", "custom"} else default


def custom_detector_parameters() -> dict[str, float]:
    """Render shared custom-detector inputs and return their current values.

    The widget keys are shared by the detector, analysis and estimation pages;
    only one page is rendered at a time, and switching pages preserves the
    values.  The selected values are copied into PSDResult.parameters.
    """
    cols = st.columns(3)
    return {
        "arm_length_m": cols[0].number_input(
            "臂长 [m]",
            min_value=1e6,
            value=DEFAULT_CUSTOM["arm_length_m"],
            step=None,
            format="%.6g",
            key="det_arm",
        ),
        "acc_noise_level": cols[1].number_input(
            "加速度噪声 [m s⁻² √Hz⁻¹]",
            min_value=1e-18,
            value=DEFAULT_CUSTOM["acc_noise_level"],
            step=None,
            format="%.6g",
            key="det_acc",
        ),
        "oms_noise_level": cols[2].number_input(
            "光学读出噪声 [m √Hz⁻¹]",
            min_value=1e-15,
            value=DEFAULT_CUSTOM["oms_noise_level"],
            step=None,
            format="%.6g",
            key="det_oms",
        ),
    }
