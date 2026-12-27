"""Page 03: wave-optics point-mass and SIS lensing of the current waveform."""
from __future__ import annotations

import json
import math

import numpy as np
import plotly.graph_objects as go
import streamlit as st

from core.context import AppContext
from core.lens import (
    PointMassLens,
    PointMassLensParameters,
    SISLens,
    SISLensParameters,
)
from core.lens.records import (
    lensing_metadata_document,
    lensing_to_npz_bytes,
    save_lensing_run,
)
from core.waveform import (
    BinaryParameters,
    WaveformError,
    WaveformGrid,
    WaveformRequest,
    generate_waveform,
    newtonian_time_to_merger_s,
)
from ui.components import callout, page_header, section_header, stat_card
from ui.plots import base_layout

SOURCE_KEY = "waveform_last_result"
LENS_RESULT_KEY = "lensing_last_result"
LENS_SAVED_KEY = "lensing_saved_run_id"

DEFAULT_SOURCE = {
    "template": "IMRPhenomD",
    "mass1": 1.0e6,
    "mass2": 1.0e6,
    "distance": 6608.0,
    "inclination_deg": 60.0,
    "f_lower": 4.0e-4,
    "f_final": 2.2e-3,
    "delta_f": 1.0 / 2.0**18,
}


def _default_source():
    grid = WaveformGrid(
        f_lower_hz=DEFAULT_SOURCE["f_lower"],
        f_final_hz=DEFAULT_SOURCE["f_final"],
        delta_f_hz=DEFAULT_SOURCE["delta_f"],
        nyquist_factor=2,
    )
    params = BinaryParameters(
        mass1_msun=DEFAULT_SOURCE["mass1"],
        mass2_msun=DEFAULT_SOURCE["mass2"],
        distance_mpc=DEFAULT_SOURCE["distance"],
        inclination_rad=math.radians(DEFAULT_SOURCE["inclination_deg"]),
    )
    request = WaveformRequest(DEFAULT_SOURCE["template"], params, grid, max_nyquist_factor=16)
    return generate_waveform(request)


def _ensure_source():
    source = st.session_state.get(SOURCE_KEY)
    if source is None:
        with st.spinner("未找到波形页结果，正在生成默认 LISA IMRPhenomD 源波形..."):
            source = _default_source()
        st.session_state[SOURCE_KEY] = source
        st.session_state.pop("waveform_saved_run_id", None)
    return source


def _source_card(source) -> None:
    params = source.parameters
    cards = st.columns(4)
    with cards[0]:
        stat_card("源波形模板", source.template, f"{source.category} · {source.native_domain}")
    with cards[1]:
        stat_card("质量", f"{params.mass1_msun:.4g} / {params.mass2_msun:.4g} M☉", "m₁ / m₂")
    with cards[2]:
        stat_card("距离", f"{params.distance_mpc:.4g} Mpc", "光度距离")
    with cards[3]:
        stat_card("频率网格", f"{source.active_sample_count} 点", f"{source.grid.f_lower_hz:.3g}–{source.grid.f_final_hz:.3g} Hz")


def _lens_parameters(kind: str):
    if kind == "point_mass":
        cols = st.columns(3)
        mass = cols[0].number_input(
            "透镜质量 M_L [M☉]", min_value=1e-3, value=1.0e8, step=None,
            format="%.6g", key="lens_pm_mass",
        )
        y = cols[1].number_input(
            "无量纲源位置 y", min_value=0.0, value=1.0, step=0.1,
            format="%.6g", key="lens_pm_y",
        )
        z = cols[2].number_input(
            "透镜红移 z_L", min_value=0.0, value=0.0, step=0.01,
            format="%.6g", key="lens_pm_z",
        )
        st.caption("w = 8πG M_L(1+z_L) f / c³；F(f) 使用 Kummer 级数，并在高 w 分支记录几何光学回退。")
        return PointMassLensParameters(mass_lens_msun=float(mass), source_position_y=float(y), z_lens=float(z))

    cols = st.columns(4)
    sigma_v = cols[0].number_input(
        "速度弥散 σ_v [km/s]", min_value=1e-4, value=20.0, step=None,
        format="%.6g", key="lens_sis_sigma",
    )
    y = cols[1].number_input(
        "无量纲源位置 y", min_value=1e-8, value=0.5, step=0.1,
        format="%.6g", key="lens_sis_y",
    )
    z = cols[2].number_input(
        "透镜红移 z_L", min_value=0.0, value=0.0, step=0.01,
        format="%.6g", key="lens_sis_z",
    )
    st.markdown("**角直径距离 [Mpc]**")
    distances = st.columns(3)
    d_l = distances[0].number_input("D_L", min_value=1e-6, value=1000.0, step=None, format="%.6g", key="lens_sis_dl")
    d_s = distances[1].number_input("D_S", min_value=1e-6, value=2000.0, step=None, format="%.6g", key="lens_sis_ds")
    d_ls = distances[2].number_input("D_LS", min_value=1e-6, value=1000.0, step=None, format="%.6g", key="lens_sis_dls")
    st.caption(
        "t_E = (1+z_L) (D_L D_S/(c D_LS)) θ_E²，w = 2π f t_E。"
        "默认 σ_v=20 km/s 使 LISA 波段的 w≈0.4–2.2，处于波光学区；典型星系 σ_v~200 km/s 会进入高 w 几何极限。"
    )
    return SISLensParameters(
        sigma_v_kms=float(sigma_v),
        source_position_y=float(y),
        z_lens=float(z),
        d_l_mpc=float(d_l),
        d_s_mpc=float(d_s),
        d_ls_mpc=float(d_ls),
    )


def _lens_label(kind: str) -> str:
    return "点质量透镜" if kind == "point_mass" else "奇异等温球透镜 (SIS)"


def _time_window(source):
    try:
        t_est = newtonian_time_to_merger_s(source.parameters.chirp_mass_msun, source.grid.f_lower_hz)
    except ValueError:
        return float(source.times_s[0]), float(source.times_s[-1])
    times = source.times_s
    lo = max(float(times[0]), -1.25 * t_est)
    hi = min(float(times[-1]), 0.25 * t_est)
    if hi <= lo:
        hi = float(times[-1])
    return lo, hi


def _plot_response(frequencies, response) -> go.Figure:
    fig = go.Figure()
    fig.add_trace(
        go.Scatter(
            x=frequencies, y=response.amplitude, mode="lines", name="|F(f)|",
            line=dict(color="#6dd3ce", width=1.5),
        )
    )
    fig.add_trace(
        go.Scatter(
            x=frequencies, y=np.abs(response.amplification) - 1.0, mode="lines",
            name="|F|-1", line=dict(color="#f2c14e", width=1.0, dash="dot"),
        )
    )
    base_layout(fig, "频率 f [Hz]", "放大因子模长 |F|", x_log=True)
    return fig


def _plot_phase(frequencies, response) -> go.Figure:
    fig = go.Figure(
        go.Scatter(
            x=frequencies, y=np.unwrap(np.angle(response.amplification)), mode="lines",
            name="arg F(f)", line=dict(color="#82baf2", width=1.4),
        )
    )
    base_layout(fig, "频率 f [Hz]", "放大因子相位（rad，unwrap）", x_log=True)
    return fig


def _plot_spectra(source, lensed) -> go.Figure:
    frequencies, source_hp, _ = source.active_band()
    _f, lensed_hp, _ = lensed.active_band()
    fig = go.Figure()
    fig.add_trace(
        go.Scatter(x=frequencies, y=np.abs(source_hp), mode="lines", name="未透镜 |h₊|",
                   line=dict(color="#8b9bb0", width=1.2))
    )
    fig.add_trace(
        go.Scatter(x=frequencies, y=np.abs(lensed_hp), mode="lines", name="透镜化 |h₊|",
                   line=dict(color="#f78fb3", width=1.3))
    )
    base_layout(fig, "频率 f [Hz]", "|h̃₊(f)|", x_log=True, y_log=True)
    return fig


def _plot_time(source, lensed) -> go.Figure:
    lo, hi = _time_window(source)
    source_mask = (source.times_s >= lo) & (source.times_s <= hi)
    lensed_mask = (lensed.times_s >= lo) & (lensed.times_s <= hi)
    fig = go.Figure()
    fig.add_trace(
        go.Scatter(
            x=source.times_s[source_mask], y=source.hp_td[source_mask], mode="lines",
            name="未透镜 h₊(t)", line=dict(color="#8b9bb0", width=1.0),
        )
    )
    fig.add_trace(
        go.Scatter(
            x=lensed.times_s[lensed_mask], y=lensed.hp_td[lensed_mask], mode="lines",
            name="透镜化 h₊(t)", line=dict(color="#6dd3ce", width=1.1),
        )
    )
    base_layout(fig, "时间 t [s]（PyCBC 原生并合时间约定）", "应变 h₊(t)")
    return fig


def _render_result(ctx: AppContext, lensed) -> None:
    section_header(
        "透镜化结果",
        "F(f) 作用于当前源波形的有效频带；保存的原始波形不被修改",
    )
    response = lensed.amplification
    frequencies = response.frequencies_hz
    cards = st.columns(4)
    with cards[0]:
        stat_card("透镜模型", _lens_label(lensed.lens_name), lensed.template)
    with cards[1]:
        stat_card("有效频点数", str(response.frequencies_hz.size), "参与 F(f) 计算")
    with cards[2]:
        stat_card("平均 |F|", f"{np.mean(response.amplitude):.4g}", "在有效频带上")
    with cards[3]:
        stat_card("计算分支", "已完成", "见下方诊断")

    tabs = st.tabs(["F(f) 模长", "F(f) 相位", "频域对比", "时域对比", "诊断"])
    with tabs[0]:
        st.plotly_chart(_plot_response(frequencies, response), width="stretch", theme=None,
                        key="lens_response_amp", config={"displaylogo": False})
        st.caption("放大因子的模长 |F(f)| 与偏离无透镜极限 1 的量。")
    with tabs[1]:
        st.plotly_chart(_plot_phase(frequencies, response), width="stretch", theme=None,
                        key="lens_response_phase", config={"displaylogo": False})
        st.caption("展开后的 F(f) 相位。相位包含选取的 Fermat 势基准与时间延迟约定。")
    with tabs[2]:
        st.plotly_chart(_plot_spectra(lensed.unlensed, lensed), width="stretch", theme=None,
                        key="lens_spectra", config={"displaylogo": False})
        st.caption("未透镜与透镜化频域应变模长。仅显示源波形的有效频带。")
    with tabs[3]:
        st.plotly_chart(_plot_time(lensed.unlensed, lensed), width="stretch", theme=None,
                        key="lens_time", config={"displaylogo": False})
        st.caption("叠加显示未透镜与透镜化 h₊(t)，使用 PyCBC 原生并合时间约定；不进行额外峰值对齐。")
    with tabs[4]:
        method_counts = lensed.diagnostics.get("method_counts", {})
        rows = [{"诊断项": "方法计数", "值": json.dumps(method_counts, ensure_ascii=False)}]
        for key in ("theta_e_rad", "time_scale_seconds", "max_series_term", "exact_w_limit"):
            if key in lensed.diagnostics:
                value = lensed.diagnostics[key]
                rows.append({"诊断项": key, "值": f"{value:.6g}" if isinstance(value, (int, float)) else str(value)})
        fallback = lensed.diagnostics.get("geometric_fallback_frequencies_hz", [])
        rows.append({"诊断项": "几何光学回退频点数", "值": str(len(fallback))})
        st.dataframe(rows, hide_index=True)
        if fallback:
            st.warning(
                f"有 {len(fallback)} 个频点使用了高 w 几何光学分支；这些频点不参与精确波光学级数。"
            )
        st.caption("点质量透镜：Kummer 级数在数值不稳定时回退几何光学；SIS：自洽的 Matsunaga-Yamamoto 级数在 w≤50 使用，高 w 使用 SIS 几何极限。")

    if lensed.lens_name == "point_mass":
        lens = PointMassLens()
        params = PointMassLensParameters(**lensed.parameters)
        mu_plus, mu_minus = lens.magnifications(params)
        delay = lens.time_delay_seconds(params)
        geometry = [
            {"几何量": "像放大率 μ₊", "值": f"{mu_plus:.6g}"},
            {"几何量": "像放大率 μ₋", "值": f"{mu_minus:.6g}"},
            {"几何量": "像间时间延迟 [s]", "值": f"{delay:.6g}"},
        ]
    else:
        lens = SISLens()
        params = SISLensParameters(**lensed.parameters)
        mu_plus, mu_minus = lens.magnifications(params)
        delay = lens.time_delay_seconds(params)
        geometry = [
            {"几何量": "爱因斯坦半径 θ_E [rad]", "值": f"{lens.einstein_radius_rad(params):.6g}"},
            {"几何量": "时间尺度 t_E [s]", "值": f"{lens.time_scale_seconds(params):.6g}"},
            {"几何量": "像放大率 μ₊", "值": f"{mu_plus:.6g}"},
            {"几何量": "像放大率 μ₋", "值": f"{mu_minus:.6g}"},
            {"几何量": "像间时间延迟 [s]", "值": f"{delay:.6g}"},
        ]
    with st.expander("几何光学像与时间延迟（仅作尺度诊断）", expanded=False):
        st.dataframe(geometry, hide_index=True)
        st.caption("这些是几何光学极限量；实际波形使用上方 F(f) 波光学结果。")

    download_cols = st.columns(4)
    with download_cols[0]:
        st.download_button(
            "下载 NPZ",
            data=lensing_to_npz_bytes(lensed),
            file_name="lensing.npz",
            mime="application/octet-stream",
            key="lens_download_npz",
        )
    with download_cols[1]:
        st.download_button(
            "下载 JSON",
            data=json.dumps(lensing_metadata_document(lensed), ensure_ascii=False, indent=2),
            file_name="lensing.json",
            mime="application/json",
            key="lens_download_json",
        )
    with download_cols[2]:
        if st.button("保存到实验记录", key="lens_save_run"):
            try:
                run = save_lensing_run(ctx.run_store, lensed)
                st.session_state[LENS_SAVED_KEY] = run.run_id
            except Exception as exc:
                st.error(f"保存失败：{type(exc).__name__}: {exc}")
    with download_cols[3]:
        st.caption("运行目录包含 lensing.json、lensing.npz 与 manifest.json。")
    saved = st.session_state.get(LENS_SAVED_KEY)
    if saved:
        st.success(f"已保存到实验记录：{saved}")


def render(ctx: AppContext) -> None:
    page_header(
        "MODULE 03 · GRAVITATIONAL LENSING",
        "透镜模型模拟",
        "在当前未透镜波形上计算点质量或奇异等温球透镜的波光学放大因子 F(f)，并生成频域/时域透镜化信号。"
        "没有实现的计算不会以占位曲线代替。",
        badge_text="阶段 3–4 · 波光学透镜",
        badge_tone="ok",
    )
    source = st.session_state.get(SOURCE_KEY)
    if source is None:
        callout(
            "尚未选择未透镜波形",
            "本页默认使用波形生成页最近一次生成的结果。当前没有该结果；点击下面的按钮或直接提交透镜参数，"
            "都会先用默认 LISA IMRPhenomD 参数生成真实源波形。",
            tone="warn",
        )
        if st.button("生成默认 LISA IMRPhenomD 源波形", key="lens_generate_default_source"):
            try:
                source = _ensure_source()
                st.rerun()
            except Exception as exc:
                st.error(f"源波形生成失败：{type(exc).__name__}: {exc}")
    else:
        _source_card(source)
        st.caption("当前源来自波形生成页最近结果；可在该页修改模板、质量和频带后返回。")

    kind = st.radio(
        "透镜模型",
        options=["point_mass", "sis"],
        format_func=_lens_label,
        horizontal=True,
        key="lens_model_kind",
    )
    with st.form("lensing_form", border=True):
        st.markdown("**透镜参数**")
        params = _lens_parameters(kind)
        submitted = st.form_submit_button("计算 F(f) 并生成透镜化波形", type="primary", width="content")

    if submitted:
        st.session_state.pop(LENS_RESULT_KEY, None)
        st.session_state.pop(LENS_SAVED_KEY, None)
        try:
            source = _ensure_source()
            lens = PointMassLens() if kind == "point_mass" else SISLens()
            lens.validate(params)
            with st.spinner("正在计算波光学 F(f) 并应用 PyCBC 频域/时域转换..."):
                lensed = lens.apply(source, params)
            st.session_state[LENS_RESULT_KEY] = lensed
        except (WaveformError, ValueError, TypeError) as exc:
            st.error(str(exc))

    lensed = st.session_state.get(LENS_RESULT_KEY)
    if lensed is None:
        callout(
            "等待透镜计算",
            "提交后会显示 F(f) 的模长/相位、透镜化频域与时域波形、几何诊断和可下载的真实数据。",
            tone="info",
        )
    else:
        _render_result(ctx, lensed)
