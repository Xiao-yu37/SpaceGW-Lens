"""Page 06: LISA / Taiji / TianQin / custom analytical effective PSDs."""
from __future__ import annotations

import numpy as np
import plotly.graph_objects as go
import streamlit as st

from core.context import AppContext
from core.detector import DETECTOR_BY_KEY, DETECTOR_KEYS, compute_detector_psd
from ui.components import page_header, section_header, stat_card
from ui.plots import base_layout

VIEW_GRID = None
COLORS = ["#6dd3ce", "#f2c14e", "#82baf2", "#ff9a86"]


def _detector_grid():
    from core.waveform import WaveformGrid

    return WaveformGrid(1.0e-4, 0.1, 1.0e-5, 2)


def _psd_figure(result) -> go.Figure:
    mask = result.frequencies_hz >= 1.0e-4
    fig = go.Figure(
        go.Scatter(
            x=result.frequencies_hz[mask], y=np.sqrt(np.maximum(result.psd[mask], 1e-300)),
            mode="lines", name=result.label, line=dict(color="#6dd3ce", width=1.4),
            hovertemplate="f=%{x:.4g} Hz<br>ASD=%{y:.3e}<extra></extra>",
        )
    )
    base_layout(fig, "频率 f [Hz]", "振幅谱密度 ASD [1/√Hz]", x_log=True, y_log=True)
    return fig


def _characteristic_figure(result) -> go.Figure:
    mask = result.frequencies_hz >= 1.0e-4
    characteristic = np.sqrt(result.frequencies_hz[mask] * np.maximum(result.psd[mask], 1e-300))
    fig = go.Figure(
        go.Scatter(
            x=result.frequencies_hz[mask], y=characteristic, mode="lines", name=result.label,
            line=dict(color="#82baf2", width=1.4),
            hovertemplate="f=%{x:.4g} Hz<br>h_c=%{y:.3e}<extra></extra>",
        )
    )
    base_layout(fig, "频率 f [Hz]", "特征应变 √(f S_n)", x_log=True, y_log=True)
    return fig


def _comparison_figure(results: dict) -> go.Figure:
    fig = go.Figure()
    for index, (key, result) in enumerate(results.items()):
        mask = result.frequencies_hz >= 1.0e-4
        fig.add_trace(go.Scatter(
            x=result.frequencies_hz[mask], y=np.sqrt(np.maximum(result.psd[mask], 1e-300)),
            mode="lines", name=DETECTOR_BY_KEY[key].short,
            line=dict(color=COLORS[index % len(COLORS)], width=1.2),
        ))
    base_layout(fig, "频率 f [Hz]", "ASD [1/√Hz]", x_log=True, y_log=True)
    return fig


def render(ctx: AppContext) -> None:
    page_header(
        "MODULE 06 · DETECTORS",
        "探测器分析",
        "检查 LISA、太极、天琴以及可调噪声参数的自定义探测器有效灵敏度曲线。"
        "曲线为单侧、天空与偏振平均的等效应变 PSD；第一版不含逐源天线响应和完整 TDI 波形。",
        badge_text="阶段 7 · 解析有效 PSD",
        badge_tone="ok",
    )
    grid = _detector_grid()
    choice = st.radio(
        "选择探测器",
        options=["lisa", "taiji", "tianqin", "custom"],
        format_func=lambda key: DETECTOR_BY_KEY[key].label,
        horizontal=True,
        key="detector_choice",
    )
    custom_params = {}
    if choice == "custom":
        cols = st.columns(3)
        custom_params = {
            "arm_length_m": cols[0].number_input("臂长 [m]", min_value=1e6, value=2.5e9, step=None, format="%.6g", key="det_arm"),
            "acc_noise_level": cols[1].number_input(
                "加速度噪声 [m s⁻² √Hz⁻¹]", min_value=1e-18, value=3.0e-15, step=None, format="%.6g", key="det_acc"
            ),
            "oms_noise_level": cols[2].number_input(
                "光学读出噪声 [m √Hz⁻¹]", min_value=1e-15, value=15.0e-12, step=None, format="%.6g", key="det_oms"
            ),
        }
        st.caption("自定义模型使用与 Taiji 相同的有效 TDI 解析响应近似；参数全部记录在结果元数据中。")

    with st.spinner("正在计算探测器有效 PSD..."):
        result = compute_detector_psd(choice, grid, **custom_params)
    frequencies = result.frequencies_hz[result.frequencies_hz >= 1.0e-4]
    psd_mask = result.frequencies_hz >= 1.0e-4
    asd = np.sqrt(np.maximum(result.psd[psd_mask], 1e-300))
    best_index = int(np.argmin(asd))

    section_header(
        f"{result.label} · {result.parameters['tdi_requested']}",
        result.source,
    )
    cards = st.columns(4)
    with cards[0]:
        stat_card("探测器", result.label, "单侧有效应变 PSD")
    with cards[1]:
        stat_card("最小 ASD", f"{asd[best_index]:.3e}", f"约 {frequencies[best_index]:.4g} Hz")
    with cards[2]:
        stat_card("臂长", f"{result.parameters['arm_length_m']:.3g} m", "解析 TDI 模型")
    with cards[3]:
        stat_card("TDI 方式", "天空/偏振平均", "第一版不计算完整 TDI 波形")

    tabs = st.tabs(["ASD", "特征应变", "PSD 数据"])
    with tabs[0]:
        st.plotly_chart(_psd_figure(result), width="stretch", theme=None, key="detector_asd", config={"displaylogo": False})
    with tabs[1]:
        st.plotly_chart(_characteristic_figure(result), width="stretch", theme=None, key="detector_characteristic", config={"displaylogo": False})
    with tabs[2]:
        rows = [
            {"频率 [Hz]": f"{frequencies[i]:.6g}", "PSD [1/Hz]": f"{result.psd[psd_mask][i]:.6e}"}
            for i in np.linspace(0, max(0, frequencies.size - 1), min(20, frequencies.size)).astype(int)
        ]
        st.dataframe(rows, hide_index=True)
    st.caption(result.notes)

    section_header("内置探测器灵敏度对比", "同一有效 PSD 定义与同一频率网格")
    with st.spinner("正在计算 LISA / Taiji / TianQin 对比曲线..."):
        comparison = {
            key: compute_detector_psd(key, grid)
            for key in ("lisa", "taiji", "tianqin")
        }
    st.plotly_chart(
        _comparison_figure(comparison), width="stretch", theme=None,
        key="detector_compare", config={"displaylogo": False},
    )
    st.caption(
        "LISA 使用 SciRD 解析曲线；Taiji 与 TianQin 使用 PyCBC analytical_space 的分析/拟合有效灵敏度。"
        "所有曲线均为一侧 PSD，不含逐源天线方向图；因此本页用于噪声模型检查，而不是最终探测率统计。"
    )
