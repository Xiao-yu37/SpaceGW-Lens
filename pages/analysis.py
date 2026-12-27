"""Page 04: lensed-signal analysis, PSD-weighted SNR and parameter scans."""
from __future__ import annotations

from dataclasses import replace

import numpy as np
import plotly.graph_objects as go
import streamlit as st

from core.analysis import snr_from_active_band
from core.context import AppContext
from core.detector import compute_detector_psd
from core.lens import PointMassLens, PointMassLensParameters, SISLens, SISLensParameters
from ui.components import callout, flow_step, page_header, section_header, stat_card
from ui.detector_controls import custom_detector_parameters, last_detector_choice
from ui.plots import base_layout
from ui.session_state import invalidate_analysis_results
from ui.theory_blocks import analysis_theory

LENS_RESULT_KEY = "lensing_last_result"
SNR_RESULT_KEY = "analysis_last_snr"
SCAN_RESULT_KEY = "analysis_last_scan"

COLORS = ["#6dd3ce", "#f2c14e", "#82baf2", "#ff9a86", "#b48cf2", "#8ce99a", "#f78fb3", "#ffd166"]


def _lens_label(kind: str) -> str:
    return "点质量透镜" if kind == "point_mass" else "SIS 透镜"


def _cumulative_snr_figure(frequencies, hp, hc, psd, df, mode, label):
    power = np.abs(hp) ** 2
    if mode == "both":
        power = power + np.abs(hc) ** 2
    cumulative = np.sqrt(np.cumsum(4.0 * power / psd * df))
    fig = go.Figure(go.Scatter(
        x=frequencies, y=cumulative, mode="lines", name=label,
        line=dict(color="#82baf2", width=1.5),
    ))
    base_layout(fig, "频率 f [Hz]", "累积 SNR", x_log=True)
    return fig


def _snr_figure(lensed, unlensed, psd_result, mode, df):
    frequencies, hp_l, hc_l = lensed.active_band()
    _f, hp_u, hc_u = unlensed.active_band()
    psd_active = psd_result.psd[lensed.band_mask]
    power_l = np.abs(hp_l) ** 2 + (np.abs(hc_l) ** 2 if mode == "both" else 0.0)
    power_u = np.abs(hp_u) ** 2 + (np.abs(hc_u) ** 2 if mode == "both" else 0.0)
    cumulative_l = np.sqrt(np.cumsum(4.0 * power_l / psd_active * df))
    cumulative_u = np.sqrt(np.cumsum(4.0 * power_u / psd_active * df))
    fig = go.Figure()
    fig.add_trace(go.Scatter(x=frequencies, y=cumulative_u, mode="lines", name="未透镜",
                             line=dict(color="#8b9bb0", width=1.3)))
    fig.add_trace(go.Scatter(x=frequencies, y=cumulative_l, mode="lines", name="透镜化",
                             line=dict(color="#6dd3ce", width=1.5)))
    base_layout(fig, "频率 f [Hz]", "累积 SNR", x_log=True)
    return fig


def _scan_figure(frequencies, traces):
    fig = go.Figure()
    for index, (label, response) in enumerate(traces):
        fig.add_trace(go.Scatter(
            x=frequencies, y=np.abs(response), mode="lines", name=label,
            line=dict(color=COLORS[index % len(COLORS)], width=1.1),
        ))
    base_layout(fig, "频率 f [Hz]", "|F(f)|", x_log=True)
    return fig


def _parse_values(text: str) -> list[float]:
    values = []
    for token in text.replace("，", ",").split(","):
        token = token.strip()
        if not token:
            continue
        value = float(token)
        if not np.isfinite(value):
            raise ValueError("scan values must be finite")
        values.append(value)
    if not values:
        raise ValueError("scan requires at least one value")
    return values


def render(ctx: AppContext) -> None:
    page_header(
        "MODULE 04 · ANALYSIS",
        "透镜化信号分析",
        "对当前透镜化结果做 PSD 加权 SNR、累计 SNR 分析和参数扫描。"
        "PSD 使用天空/偏振平均有效灵敏度；没有逐源天线响应或完整 TDI 波形。",
        badge_text="阶段 5 · PSD 加权分析",
        badge_tone="ok",
    )
    analysis_theory()
    lensed = st.session_state.get(LENS_RESULT_KEY)
    if lensed is None:
        callout(
            "尚无透镜化结果",
            "请先到 03 透镜模型模拟页计算点质量或 SIS 透镜化波形。分析页会直接复用该真实结果，"
            "不会在缺少波形时伪造 SNR 或放大因子曲线。",
            tone="warn",
        )
        section_header("从这里开始", "先准备真实波形，再施加透镜，最后回到本页")
        steps = st.columns(3)
        with steps[0]:
            flow_step(
                1,
                "准备未透镜波形",
                "在波形生成页选择模板、质量、距离和频带，得到真实的未透镜波形。",
            )
            st.markdown(
                '<a class="sgw-link-button" href="?page=waveform">打开波形生成 →</a>',
                unsafe_allow_html=True,
            )
        with steps[1]:
            flow_step(
                2,
                "施加点质量或 SIS 透镜",
                "在透镜模型模拟页输入透镜参数，计算波光学放大因子 F(f) 与透镜化波形。",
            )
            st.markdown(
                '<a class="sgw-link-button" href="?page=lens">打开透镜模型模拟 →</a>',
                unsafe_allow_html=True,
            )
        with steps[2]:
            flow_step(
                3,
                "返回本页进行 SNR 分析",
                "计算 PSD 加权 SNR、累计 SNR 和透镜参数扫描；所有曲线都来自上一步的真实结果。",
            )
        return

    lens_label = _lens_label(lensed.lens_name)
    st.markdown(
        f"""<div class="sgw-card">
        <div class="sgw-kicker">Current lensed result</div>
        <p><strong>{lens_label}</strong> × {lensed.template} · 参数 {lensed.parameters}</p>
        </div>""",
        unsafe_allow_html=True,
    )

    detector_options = ["lisa", "taiji", "tianqin", "custom"]
    previous_detector = last_detector_choice()
    cols = st.columns(3)
    detector = cols[0].selectbox(
        "探测器有效 PSD", options=detector_options,
        index=detector_options.index(previous_detector),
        format_func=lambda key: {
            "lisa": "LISA",
            "taiji": "太极 (Taiji)",
            "tianqin": "天琴 (TianQin)",
            "custom": "自定义探测器",
        }[key],
        key="analysis_detector",
        on_change=invalidate_analysis_results,
    )
    mode = cols[1].selectbox(
        "SNR 偏振模式", options=["plus", "both"],
        format_func=lambda value: "单偏振 h+" if value == "plus" else "双偏振功率和",
        key="analysis_mode",
        on_change=invalidate_analysis_results,
    )
    submitted = cols[2].button("计算 SNR", type="primary", width="content")
    custom_params = custom_detector_parameters() if detector == "custom" else {}
    st.caption(
        "切换探测器或偏振模式会自动清除上一次 SNR 和参数扫描结果；"
        "新的图表、数值仍来自当前透镜化结果和本页同一套参数。"
        "自定义探测器的臂长和噪声参数会写入 PSD 结果元数据并用于 lensed/unlensed SNR 与累计 SNR。"
    )

    psd_result = None
    if submitted:
        with st.spinner("正在计算探测器 PSD 与 PSD 加权 SNR..."):
            psd_result = compute_detector_psd(detector, lensed.grid, **custom_params)
            psd_active = psd_result.psd[lensed.band_mask]
            frequencies, hp_l, hc_l = lensed.active_band()
            _f, hp_u, hc_u = lensed.unlensed.active_band()
            lensed_snr = snr_from_active_band(
                hp_l, hc_l, psd_active, delta_f_hz=lensed.grid.delta_f_hz,
                frequencies_hz=frequencies, detector=detector, detector_label=psd_result.label,
                tdi=psd_result.tdi, mode=mode, psd_source=psd_result.source,
            )
            unlensed_snr = snr_from_active_band(
                hp_u, hc_u, psd_active, delta_f_hz=lensed.grid.delta_f_hz,
                frequencies_hz=frequencies, detector=detector, detector_label=psd_result.label,
                tdi=psd_result.tdi, mode=mode, psd_source=psd_result.source,
            )
            st.session_state[SNR_RESULT_KEY] = {
                "detector": detector,
                "mode": mode,
                "psd_result": psd_result,
                "lensed": lensed_snr,
                "unlensed": unlensed_snr,
            }

    snr_payload = st.session_state.get(SNR_RESULT_KEY)
    if snr_payload is not None:
        section_header("PSD 加权 SNR", f"{snr_payload['psd_result'].label} · {'单偏振' if snr_payload['mode']=='plus' else '双偏振功率和'}")
        cards = st.columns(4)
        with cards[0]:
            stat_card("透镜化 SNR", f"{snr_payload['lensed'].snr:.5g}", "所选有效频点与偏振模式")
        with cards[1]:
            stat_card("未透镜 SNR", f"{snr_payload['unlensed'].snr:.5g}", "同一 PSD 与频带")
        with cards[2]:
            ratio = snr_payload["lensed"].snr / max(snr_payload["unlensed"].snr, 1e-300)
            stat_card("透镜化 SNR / 未透镜 SNR", f"{ratio:.4g}", "诊断比值，不是探测概率")
        with cards[3]:
            stat_card("频率点数", str(snr_payload["lensed"].frequency_count), "有效频带内")
        st.plotly_chart(
            _snr_figure(lensed, lensed.unlensed, snr_payload["psd_result"], snr_payload["mode"], lensed.grid.delta_f_hz),
            width="stretch", theme=None, key="analysis_cumulative_snr", config={"displaylogo": False},
        )
        st.caption(
            "累积 SNR 的平方是 4 Σ |h|²/S_n(f) Δf 的累积和；曲线从低到高累积到有效频带上限。"
            "PSD 为单侧、天空/偏振平均有效曲线，不含逐源天线方向图。"
        )

    section_header("放大因子参数扫描", "固定当前透镜模型和源波形，扫描 y 或尺度参数")
    if lensed.lens_name == "point_mass":
        scan_options = ["source_position_y", "mass_lens_msun"]
        scale_label = "M_L [M☉]"
        default_values = "0.2, 0.5, 1.0, 2.0, 5.0"
    else:
        scan_options = ["source_position_y", "sigma_v_kms"]
        scale_label = "σ_v [km/s]"
        default_values = "0.2, 0.5, 1.0, 2.0, 5.0"
    with st.form("analysis_scan_form", border=True):
        cols = st.columns(3)
        scan_parameter = cols[0].selectbox(
            "扫描参数", options=scan_options,
            format_func=lambda name: "无量纲源位置 y" if name == "source_position_y" else scale_label,
            key="analysis_scan_parameter",
        )
        values_text = cols[1].text_input("扫描值（逗号分隔）", value=default_values, key="analysis_scan_values")
        scan_submitted = cols[2].form_submit_button("运行参数扫描", width="content")

    if scan_submitted:
        try:
            scan_values = _parse_values(values_text)
            run_scan = st.session_state.get("analysis_scan_result")
            if scan_parameter == "source_position_y":
                if lensed.lens_name == "point_mass":
                    base = PointMassLensParameters(**lensed.parameters)
                    lens = PointMassLens()
                    labels = [f"y={value:g}" for value in scan_values]
                    variants = [replace(base, source_position_y=float(value)) for value in scan_values]
                else:
                    base = SISLensParameters(**lensed.parameters)
                    lens = SISLens()
                    labels = [f"y={value:g}" for value in scan_values]
                    variants = [replace(base, source_position_y=float(value)) for value in scan_values]
            else:
                if lensed.lens_name == "point_mass":
                    base = PointMassLensParameters(**lensed.parameters)
                    lens = PointMassLens()
                    labels = [f"M={value:.3g} M☉" for value in scan_values]
                    variants = [replace(base, mass_lens_msun=float(value)) for value in scan_values]
                else:
                    base = SISLensParameters(**lensed.parameters)
                    lens = SISLens()
                    labels = [f"σ={value:g} km/s" for value in scan_values]
                    variants = [replace(base, sigma_v_kms=float(value)) for value in scan_values]
            with st.spinner("正在计算参数扫描与每个扫描点的 SNR..."):
                psd_result = compute_detector_psd(detector, lensed.grid, **custom_params)
                psd_active = psd_result.psd[lensed.band_mask]
                frequencies, hp_u, hc_u = lensed.unlensed.active_band()
                traces = []
                table = []
                for label, params in zip(labels, variants):
                    try:
                        response = lens.amplification(frequencies, params)
                        factor = response.amplification
                        snr = snr_from_active_band(
                            hp_u * factor, hc_u * factor, psd_active,
                            delta_f_hz=lensed.grid.delta_f_hz, frequencies_hz=frequencies,
                            detector=psd_result.detector, detector_label=psd_result.label,
                            tdi=psd_result.tdi, mode="plus", psd_source=psd_result.source,
                        )
                        traces.append((label, factor))
                        table.append({"扫描值": label, "SNR(h+)": f"{snr.snr:.5g}", "最大 |F|": f"{np.max(response.amplitude):.5g}"})
                    except Exception as exc:
                        table.append({"扫描值": label, "SNR(h+)": "失败", "最大 |F|": str(exc)})
                st.session_state[SCAN_RESULT_KEY] = {
                    "frequencies": frequencies,
                    "traces": traces,
                    "table": table,
                    "scan_parameter": scan_parameter,
                }
        except Exception as exc:
            st.error(f"参数扫描失败：{type(exc).__name__}: {exc}")

    scan_payload = st.session_state.get(SCAN_RESULT_KEY)
    if scan_payload is not None:
        st.plotly_chart(
            _scan_figure(scan_payload["frequencies"], scan_payload["traces"]),
            width="stretch", theme=None, key="analysis_scan_figure", config={"displaylogo": False},
        )
        st.dataframe(scan_payload["table"], hide_index=True)
        st.caption(
            "扫描保持当前源波形、探测器和网格不变；每个扫描点重新计算真实的 F(f) 与 SNR。"
            "SIS 在较低速度弥散、波光学区会因为精确级数而更慢。"
        )
