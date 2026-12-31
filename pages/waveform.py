"""Page 02: real PyCBC/LALSuite waveform generation and comparison-ready data."""
from __future__ import annotations

import json
import math

import numpy as np
import plotly.graph_objects as go
import streamlit as st

from core.context import AppContext
from core.waveform import (
    BinaryParameters,
    ComparisonResult,
    WaveformError,
    WaveformGrid,
    WaveformRequest,
    common_active_frequencies,
    compare_templates,
    comparison_metrics,
    f_isco_hz,
    generate_waveform,
    newtonian_time_to_merger_s,
    phase_alignment,
    save_waveform_run,
    waveform_metadata_document,
    waveform_to_npz_bytes,
)
from core.waveform.derived import derived_quantities
from core.waveform.catalog import (
    CATEGORY_ORDER,
    CATEGORY_TITLES,
    PROBE_DATE,
    PROBE_NOTE,
    PROBE_SETTINGS,
    STATUS_LABELS,
    TEMPLATES,
    TEMPLATES_BY_NAME,
    TESTED_LALSUITE_VERSION,
    TESTED_PYCBC_VERSION,
    status_counts,
    templates_for_category,
)
from ui.components import callout, page_header, pill, safe, section_header, stat_card
from ui.plots import base_layout as _shared_base_layout
from ui.plots import CROSS_COLOR, PLUS_COLOR, SERIES_COLORS
from ui.session_state import WAVEFORM_BAND_POLICY_KEY, WAVEFORM_BAND_POLICY_VERSION, invalidate_after_waveform
from ui.theory_blocks import waveform_theory

RESULT_KEY = "waveform_last_result"
SAVED_RUN_KEY = "waveform_saved_run_id"
COMPARISON_KEY = "waveform_last_comparison"

COMPARISON_COLORS = list(SERIES_COLORS)

STATUS_TONES = {
    "verified": "ok",
    "verified_nonspinning": "warn",
    "blocked_missing_data": "blocked",
}
SPIN_MODE_LABELS = {
    "none": "不支持自旋",
    "aligned": "仅对齐自旋",
    "full": "三维自旋/进动",
}
CATEGORY_SHORT_TITLES = {
    "PN": "后牛顿（PN）",
    "IMR": "IMR 现象学",
    "EOB": "有效单体（EOB）",
}

DEFAULTS = {
    "mass1": 1.0e6,
    "mass2": 1.0e6,
    "distance": 6608.0,
    "inclination_deg": 60.0,
    "phase_deg": 0.0,
    "f_lower": 4.0e-4,
    "f_final": 8.8e-3,
    "delta_f": 1.0 / 2**18,
}


def _template_card(item, *, selected: bool = False) -> str:
    tone = STATUS_TONES.get(item.status, "info")
    status_label = STATUS_LABELS.get(item.status, item.status)
    border = "border-color:rgba(109,211,206,.36);" if selected else ""
    return f"""
    <div class="sgw-card" style="{border}">
      <div style="display:flex;align-items:center;justify-content:space-between;gap:.5rem;">
        <span class="sgw-kicker" style="margin:0;">{safe(item.category)} · {safe(item.domain)}</span>
        {pill(status_label, tone)}
      </div>
      <h3>{safe(item.name)}</h3>
      <p><strong style="color:var(--sgw-text);">主要阶段：</strong>{safe(item.stage)}</p>
      <p style="margin-top:.25rem;"><strong style="color:var(--sgw-text);">自旋：</strong>{safe(SPIN_MODE_LABELS.get(item.spin_mode, item.spin_mode))}</p>
      <p style="margin-top:.35rem;">{safe(item.limitation)}</p>
    </div>
    """


def _fit(value: object) -> float:
    return float(value)


def _format_seconds(value: float) -> str:
    if not math.isfinite(value):
        return "—"
    if abs(value) < 1e-3:
        return f"{value * 1e6:.1f} µs"
    if abs(value) < 1.0:
        return f"{value * 1e3:.2f} ms"
    return f"{value:.3f} s"


def _time_series_view(result, *, full: bool = False, merger: bool = False):
    """Return a merger-centered display window or the complete period.

    The stored result keeps PyCBC's native time convention.  For display, the
    periodic FFT series is rolled so the coalescence is at t=0 and the
    post-merger ringdown is not cut off at the cycle boundary.
    """
    from core.waveform.transform import centered_time_series

    times, hp, hc = centered_time_series(
        result.times_s, result.hp_td, result.hc_td, merger_time_s=0.0
    )
    if full:
        return times, hp, hc
    if merger:
        mask = (times >= -5000.0) & (times <= 1000.0)
        return times[mask], hp[mask], hc[mask]
    if result.native_domain == "td":
        native_duration = float(result.metadata.get("native_td_duration_s", 5000.0))
        start = -max(5000.0, native_duration)
        mask = (times >= start) & (times <= 1000.0)
        if not np.any(mask):
            return times, hp, hc
        return times[mask], hp[mask], hc[mask]

    try:
        t_est = newtonian_time_to_merger_s(result.parameters.chirp_mass_msun, result.grid.f_lower_hz)
    except ValueError:
        return times, hp, hc
    start = -1.25 * t_est
    end = min(1000.0, max(100.0, 0.05 * t_est))
    mask = (times >= start) & (times <= end)
    if not np.any(mask):
        return times, hp, hc
    return times[mask], hp[mask], hc[mask]


def _base_layout(fig, x_title: str, y_title: str, *, x_log: bool = False, y_log: bool = False) -> None:
    _shared_base_layout(fig, x_title, y_title, x_log=x_log, y_log=y_log)


def _time_figure(result, *, full: bool = False, merger: bool = False):
    times, hp, hc = _time_series_view(result, full=full, merger=merger)
    fig = go.Figure()
    fig.add_trace(
        go.Scatter(
            x=times,
            y=hp,
            mode="lines",
            name="h<sub>+</sub>",
            line=dict(color=PLUS_COLOR, width=1.2),
            hovertemplate="t=%{x:.5g} s<br>h<sub>+</sub>=%{y:.3e}<extra></extra>",
        )
    )
    if np.any(np.abs(hc) > 0.0):
        fig.add_trace(
            go.Scatter(
                x=times,
                y=hc,
                mode="lines",
                name="h<sub>×</sub>",
                line=dict(color=CROSS_COLOR, width=1.0, dash="dot"),
                hovertemplate="t=%{x:.5g} s<br>h<sub>×</sub>=%{y:.3e}<extra></extra>",
            )
        )
    _base_layout(
        fig,
        "时间 t [s]（显示对齐并合，t=0；存储数据保留 PyCBC 原生约定）",
        "应变 h(t)",
    )
    return fig


def _amplitude_figure(result):
    freqs, hp, hc = result.active_band()
    hp_abs = np.abs(hp)
    hc_abs = np.abs(hc)
    hp_mask = hp_abs > 0.0
    hc_mask = hc_abs > 0.0
    fig = go.Figure()
    if np.any(hp_mask):
        fig.add_trace(
            go.Scatter(
                x=freqs[hp_mask],
                y=hp_abs[hp_mask],
                mode="lines",
                name="|h<sub>+</sub>|",
                line=dict(color=PLUS_COLOR, width=1.25),
                hovertemplate="f=%{x:.5g} Hz<br>|h<sub>+</sub>|=%{y:.3e}<extra></extra>",
            )
        )
    if np.any(hc_mask):
        fig.add_trace(
            go.Scatter(
                x=freqs[hc_mask],
                y=hc_abs[hc_mask],
                mode="lines",
                name="|h<sub>×</sub>|",
                line=dict(color=CROSS_COLOR, width=1.0, dash="dot"),
                hovertemplate="f=%{x:.5g} Hz<br>|h<sub>×</sub>|=%{y:.3e}<extra></extra>",
            )
        )
    _base_layout(fig, "频率 f [Hz]", "|h̃(f)|", x_log=True, y_log=True)
    # Explicit tick formats keep the logarithmic amplitude axis readable when
    # the strain spans many orders of magnitude.
    fig.update_xaxes(tickformat=".3g")
    fig.update_yaxes(tickformat=".1e")
    fig.update_layout(margin=dict(l=86, r=18, t=26, b=58))
    return fig


def _phase_figure(result):
    freqs, hp, _hc = result.active_band()
    amplitude = np.abs(hp)
    if amplitude.size == 0:
        return None
    threshold = float(np.max(amplitude)) * 1e-12
    mask = amplitude > threshold
    if not np.any(mask):
        return None
    phase = np.unwrap(np.angle(hp[mask]))
    phase = phase - phase[0]
    fig = go.Figure(
        go.Scatter(
            x=freqs[mask],
            y=phase,
            mode="lines",
            name="arg h<sub>+</sub>",
            line=dict(color="#82baf2", width=1.2),
            hovertemplate="f=%{x:.5g} Hz<br>phase=%{y:.4g} rad<extra></extra>",
        )
    )
    _base_layout(fig, "频率 f [Hz]", "解缠相位（相对首点，rad）", x_log=True)
    return fig


def _number_or_none(value: object) -> float | None:
    try:
        number = float(value)
    except (TypeError, ValueError):
        return None
    return number if math.isfinite(number) else None


def _render_result(ctx: AppContext, result) -> None:
    st.session_state[RESULT_KEY] = result

    summary = result.summary()
    st.markdown(
        f"""
        <div class="sgw-card">
          <div class="sgw-kicker" style="margin-bottom:.35rem;">Generated waveform</div>
          <div style="display:flex;flex-wrap:wrap;gap:.45rem;margin-bottom:.55rem;">
            {pill(result.template, "ok")}
            {pill(summary["native_domain"].upper(), "info")}
            {pill("有效频点 " + str(summary["n_freq_band"]), "muted")}
            {pill("时间样点 " + str(summary["n_time"]), "muted")}
          </div>
          <p>最近一次生成：{safe(result.template)}（{safe(result.category)}，原生域 {safe(result.native_domain)}）。</p>
        </div>
        """,
        unsafe_allow_html=True,
    )

    stats = st.columns(4)
    with stats[0]:
        stat_card("有效频点", str(summary["n_freq_band"]), f"f ≤ {summary['f_active_max_hz']:.6g} Hz")
    with stats[1]:
        stat_card("时间步长", f"{summary['delta_t_s']:.4g} s", f"总时长 {summary['duration_s']:.6g} s")
    with stats[2]:
        stat_card(
            "生成耗时",
            _format_seconds(summary["generation_seconds"]),
            f"PyCBC 调用 {_format_seconds(summary.get('pycbc_seconds', float('nan')))}",
        )
    with stats[3]:
        stat_card(
            "时间采样倍率",
            f"{summary['nyquist_factor']}×",
            f"f_Nyq={summary['f_nyquist_hz']:.6g} Hz",
        )

    derived = derived_quantities(result)
    section_header("波形派生量与频段阶段", "真实结果计算；f_ISCO 仅作尺度参考")
    derived_cols = st.columns(4)
    with derived_cols[0]:
        stat_card(
            "质量",
            f"{derived['total_mass_msun']:.5g} M☉",
            f"啁啾质量 {derived['chirp_mass_msun']:.5g} M☉",
        )
    with derived_cols[1]:
        stat_card("对称质量比 η", f"{derived['symmetric_mass_ratio']:.5g}", "0 < η ≤ 0.25")
    with derived_cols[2]:
        cycles = "—" if derived["phase_cycles_in_band"] is None else f"{derived['phase_cycles_in_band']:.4g}"
        stat_card("有效频带相位覆盖", f"{cycles} cycles", f"f_ISCO={derived['f_isco_hz']:.5g} Hz")
    with derived_cols[3]:
        stat_card("FFT 时长", f"{derived['fft_duration_s']:.5g} s", f"f_Nyq={derived['nyquist_hz']:.5g} Hz")
    st.caption(derived["stage_hint"])
    st.caption(derived["source_frame_note"])

    if result.warnings:
        with st.expander(f"生成警告与限制（{len(result.warnings)}）", expanded=True):
            for warning in result.warnings:
                st.warning(warning)

    fig_time = _time_figure(result)
    fig_amp = _amplitude_figure(result)
    fig_phase = _phase_figure(result)

    tabs = st.tabs(["时域波形", "频域振幅", "频域相位", "运行信息"])
    with tabs[0]:
        time_view = st.radio(
            "时间视图",
            options=["并合/铃宕放大", "信号窗口", "完整时间轴"],
            index=0,
            horizontal=True,
            key="waveform_time_view",
        )
        if time_view == "完整时间轴":
            time_figure = _time_figure(result, full=True)
        elif time_view == "并合/铃宕放大":
            time_figure = _time_figure(result, merger=True)
        else:
            time_figure = fig_time
        st.plotly_chart(
            time_figure,
            width="stretch",
            theme=None,
            key="waveform_time_plot",
            config={"displaylogo": False},
        )
        st.caption(
            "默认显示并合前后窗口（约 −5000–1000 s）。频域模板经循环平移把并合对齐到 t=0，"
            "以便显示并合后的铃宕；存储数据仍保留 PyCBC 原生时间约定，不改变频率内容，"
            "也没有施加额外时间窗。完整时间轴会显示一个完整周期；不同模板的相位/时间约定仍需对齐后再比较。"
        )
    with tabs[1]:
        st.plotly_chart(fig_amp, width="stretch", theme=None, key="waveform_amplitude_plot", config={"displaylogo": False})
        st.caption("活动频带内的频域振幅，横纵坐标均为对数。")
    with tabs[2]:
        if fig_phase is None:
            st.info("当前活动频带内没有可用的非零 h₊ 振幅。")
        else:
            st.plotly_chart(fig_phase, width="stretch", theme=None, key="waveform_phase_plot", config={"displaylogo": False})
            st.caption(
                "h₊ 的解缠相位，已减去首个有效频点的相位。不同模板可能使用不同的原生时间/相位约定，"
                "跨模板比较前需要额外对齐。"
            )
    with tabs[3]:
        st.json(waveform_metadata_document(result))

    metadata_payload = json.dumps(
        waveform_metadata_document(result), ensure_ascii=False, indent=2
    ).encode("utf-8")
    npz_payload = waveform_to_npz_bytes(result)

    action_cols = st.columns(3)
    with action_cols[0]:
        st.download_button(
            "下载波形数据（NPZ）",
            data=npz_payload,
            file_name=f"spacegw_{result.template}.npz",
            mime="application/octet-stream",
            key="waveform_download_npz",
            width="stretch",
        )
    with action_cols[1]:
        st.download_button(
            "下载元数据（JSON）",
            data=metadata_payload,
            file_name=f"spacegw_{result.template}.json",
            mime="application/json",
            key="waveform_download_json",
            width="stretch",
        )
    with action_cols[2]:
        saved_id = st.session_state.get(SAVED_RUN_KEY)
        if saved_id:
            st.success("已保存到实验记录")
        elif st.button("保存到实验记录", key="waveform_save_run", width="stretch"):
            try:
                run = save_waveform_run(ctx.run_store, result)
                st.session_state[SAVED_RUN_KEY] = run.run_id
                st.rerun()
            except Exception as exc:
                st.error(f"保存失败：{type(exc).__name__}: {exc}")

    if st.session_state.get(SAVED_RUN_KEY):
        st.caption(f"实验记录：{st.session_state[SAVED_RUN_KEY]}（manifest.json 与 artifacts/waveform.npz）")


def _comparison_amplitude_figure(successful_items) -> go.Figure:
    fig = go.Figure()
    for index, item in enumerate(successful_items):
        result = item.result
        freqs, hp, hc = result.active_band()
        hp_abs = np.abs(hp)
        hc_abs = np.abs(hc)
        color = COMPARISON_COLORS[index % len(COMPARISON_COLORS)]
        if np.any(hp_abs > 0.0):
            fig.add_trace(
                go.Scatter(
                    x=freqs,
                    y=hp_abs,
                    mode="lines",
                    name=f"{result.template} (h<sub>+</sub>)",
                    line=dict(color=color, width=1.15),
                    hovertemplate=f"{safe(result.template)}<br>f=%{{x:.5g}} Hz<br>|h<sub>+</sub>|=%{{y:.3e}}<extra></extra>",
                )
            )
        if np.any(hc_abs > 0.0):
            fig.add_trace(
                go.Scatter(
                    x=freqs,
                    y=hc_abs,
                    mode="lines",
                    name=f"{result.template} (h<sub>×</sub>)",
                    line=dict(color=color, width=0.75, dash="dot"),
                    opacity=0.65,
                    hovertemplate=f"{safe(result.template)}<br>f=%{{x:.5g}} Hz<br>|h<sub>×</sub>|=%{{y:.3e}}<extra></extra>",
                )
            )
    _base_layout(fig, "频率 f [Hz]", "|h̃(f)|", x_log=True, y_log=True)
    fig.update_xaxes(tickformat=".3g")
    fig.update_yaxes(tickformat=".1e")
    fig.update_layout(margin=dict(l=86, r=18, t=26, b=58))
    return fig


def _comparison_phase_figure(successful_items) -> go.Figure:
    fig = go.Figure()
    for index, item in enumerate(successful_items):
        result = item.result
        frequencies, hp = result.active_band()[:2]
        aligned = phase_alignment(frequencies, hp)
        fig.add_trace(
            go.Scatter(
                x=aligned.frequencies_hz,
                y=aligned.phase_rad,
                mode="lines",
                name=result.template,
                line=dict(color=COMPARISON_COLORS[index % len(COMPARISON_COLORS)], width=1.15),
                hovertemplate=f"{safe(result.template)}<br>f=%{{x:.5g}} Hz<br>phase=%{{y:.4g}} rad<extra></extra>",
            )
        )
    _base_layout(fig, "频率 f [Hz]", "对齐后相位（rad）", x_log=True)
    return fig


def _comparison_time_figure(successful_items, params, f_lower_hz: float) -> go.Figure:
    t_est = newtonian_time_to_merger_s(params.chirp_mass_msun, f_lower_hz)
    lo = -1.25 * t_est
    hi = 0.25 * t_est
    fig = go.Figure()
    for index, item in enumerate(successful_items):
        result = item.result
        times, hp, _hc = _time_series_view(result)
        mask = (times >= lo) & (times <= hi)
        if not np.any(mask):
            continue
        fig.add_trace(
            go.Scatter(
                x=times[mask],
                y=hp[mask],
                mode="lines",
                name=result.template,
                line=dict(color=COMPARISON_COLORS[index % len(COMPARISON_COLORS)], width=1.0),
                hovertemplate=f"{safe(result.template)}<br>t=%{{x:.5g}} s<br>h<sub>+</sub>=%{{y:.3e}}<extra></extra>",
            )
        )
    _base_layout(fig, "时间 t [s]（PyCBC 原生并合时间约定）", "应变 h<sub>+</sub>(t)")
    return fig


def _render_comparison(comparison: ComparisonResult | None) -> None:
    if comparison is None:
        return
    section_header(
        "多模板比较",
        "同一源参数与统一频率网格；跳过/失败的模板会明确列出，不参与叠加图",
    )
    rows: list[dict[str, str]] = []
    status_labels = {"ok": "成功", "skipped": "跳过（不兼容）", "failed": "失败"}
    for item in comparison.items:
        template = TEMPLATES_BY_NAME.get(item.template)
        result = item.result
        rows.append(
            {
                "模板": item.template,
                "类别": (result.category if result else (template.category if template else "—")),
                "状态": status_labels.get(item.status, item.status),
                "原生域": (result.native_domain if result else "—"),
                "有效频点": str(result.active_sample_count) if result else "—",
                "生成耗时": _format_seconds(result.generation_seconds) if result else "—",
                "说明": (item.error or "")[:220],
            }
        )
    st.dataframe(rows, hide_index=True)

    if comparison.unsuccessful_items:
        with st.expander(
            f"跳过/失败原因（{len(comparison.unsuccessful_items)}）", expanded=False
        ):
            for item in comparison.unsuccessful_items:
                st.warning(f"{item.template}：{item.status} — {item.error or '无详细信息'}")

    successful = comparison.successful_items
    if len(successful) < 2:
        st.info("至少需要两个模板成功生成，才能进行多模板可视化比较。")
        return

    if len({item.result.grid.n_band for item in successful}) != 1:
        st.warning("成功模板的有效频点长度不一致，无法叠加比较。")
        return

    try:
        common_frequencies = common_active_frequencies([item.result for item in successful])
    except ValueError as exc:
        st.warning(str(exc))
        return
    if common_frequencies.size == 0:
        st.info("成功模板没有共同的非空有效频点。")
        return

    st.markdown(
        f"""
        <div class="sgw-card">
          <div class="sgw-kicker" style="margin-bottom:.35rem;">Comparison diagnostics</div>
          <p>
            比较使用相同源参数、网格与噪声无关的源端波形；图表为诊断用途，不是探测器 SNR 或贝叶斯证据。
            相位对齐会消去各模板在共同参考频率处的常数相位和局部群延迟斜率，保存的原始波形不变。
          </p>
        </div>
        """,
        unsafe_allow_html=True,
    )

    tabs = st.tabs(["振幅对比", "相位对比", "时域对比", "差异指标"])
    with tabs[0]:
        st.plotly_chart(
            _comparison_amplitude_figure(successful),
            width="stretch",
            theme=None,
            key="waveform_compare_amplitude_plot",
            config={"displaylogo": False},
        )
        st.caption("各模板的 |h̃(f)|；横纵坐标对数，活动频带相同。")
    with tabs[1]:
        st.plotly_chart(
            _comparison_phase_figure(successful),
            width="stretch",
            theme=None,
            key="waveform_compare_phase_plot",
            config={"displaylogo": False},
        )
        st.caption(
            "对齐后的 h₊ 相位：在每个模板的参考频率处消去常数相位和局部群延迟斜率；"
            "剩余差异反映模型间的相位演化差异。"
        )
    with tabs[2]:
        st.plotly_chart(
            _comparison_time_figure(successful, comparison.base_request.parameters, comparison.base_request.grid.f_lower_hz),
            width="stretch",
            theme=None,
            key="waveform_compare_time_plot",
            config={"displaylogo": False},
        )
        st.caption(
            "按 PyCBC 原生并合时间约定叠加；仅显示估算的并合前后窗口，不应用额外模板间峰值对齐。"
        )
    with tabs[3]:
        reference = successful[0].result
        metric_rows = []
        for item in successful[1:]:
            try:
                metrics = comparison_metrics(reference, item.result)
            except ValueError as exc:
                metric_rows.append({"模板": item.template, "说明": str(exc)})
                continue
            metric_rows.append(
                {
                    "模板": item.template,
                    "相位 RMS [rad]": f"{metrics['phase_rms_rad']:.4g}",
                    "最大相位差 [rad]": f"{metrics['phase_max_abs_rad']:.4g}",
                    "对数振幅 RMS": f"{metrics['log_amplitude_rms']:.4g}",
                    "有效比较频点": f"{metrics['frequency_count']:.0f}",
                }
            )
        if metric_rows:
            st.dataframe(metric_rows, hide_index=True)
            st.caption(
                f"参考模板：{reference.template}。相位在共同参考频率（约 {float(np.sqrt(common_frequencies[0] * common_frequencies[-1])):.5g} Hz）"
                "处对齐；指标不做 PSD 加权，只用于诊断。"
            )
        else:
            st.info("仅在两个或更多模板成功时计算差异指标。")


def _render_catalog_expander() -> None:
    with st.expander("模板目录与兼容性检查", expanded=False):
        for category in CATEGORY_ORDER:
            items = templates_for_category(category)
            st.markdown(
                f'<div class="sgw-section-header" style="margin-top:.6rem;"><h2>{safe(CATEGORY_TITLES[category])}</h2>'
                f'<span class="sgw-section-hint">{len(items)} 种模板</span></div>',
                unsafe_allow_html=True,
            )
            columns = st.columns(len(items))
            for column, item in zip(columns, items):
                with column:
                    st.markdown(_template_card(item), unsafe_allow_html=True)
        callout(
            "兼容性测试的边界",
            PROBE_NOTE
            + " SpinTaylorT4 与 IMRPhenomPv2 的三维自旋进动组合已在 2026-12-27 的本地检查中生成成功；"
            "但这不等于所有质量、自旋和频带均已验证。SEOBNRv4_ROM 仍缺少官方 LAL 数据文件。",
            tone="warn",
        )
        rows = [{"参数": key, "值": str(value)} for key, value in PROBE_SETTINGS.items()]
        st.dataframe(rows, hide_index=True)
        st.caption(
            f"PyCBC {TESTED_PYCBC_VERSION} · LALSuite {TESTED_LALSUITE_VERSION} · 检查日期 {PROBE_DATE}。"
        )


def render(ctx: AppContext) -> None:
    counts = status_counts()
    if (
        RESULT_KEY in st.session_state
        and st.session_state.get(WAVEFORM_BAND_POLICY_KEY) != WAVEFORM_BAND_POLICY_VERSION
    ):
        # Old-session results may have been generated with the pre-complete IMR
        # band.  Clear them once so the page cannot keep showing a stale shape.
        st.session_state.pop(RESULT_KEY, None)
        st.session_state.pop(COMPARISON_KEY, None)
        st.session_state.pop(SAVED_RUN_KEY, None)
    page_header(
        "MODULE 02 · WAVEFORMS",
        "波形生成",
        "使用 PyCBC/LALSuite 生成真实双黑洞波形，并把源参数、频率网格、原生时域/频域结果与转换规则一并记录。"
        "PN、IMR、EOB 模板按理论类别组织；多模板比较将复用同一参数与网格接口。",
        badge_text="阶段 2 · 单模板生成已接入",
        badge_tone="ok",
    )
    waveform_theory()

    chooser = st.columns([1.1, 1.2])
    with chooser[0]:
        category = st.radio(
            "理论类别",
            options=CATEGORY_ORDER,
            index=1,
            format_func=lambda code: CATEGORY_SHORT_TITLES.get(code, code),
            horizontal=True,
            key="waveform_category",
        )
        names = [item.name for item in templates_for_category(category)]
        if st.session_state.get("waveform_template") not in names:
            st.session_state["waveform_template"] = names[0]
        selected_name = st.radio(
            "波形模板",
            options=names,
            format_func=lambda name: f"{name} · {TEMPLATES_BY_NAME[name].domain}",
            horizontal=True,
            key="waveform_template",
        )
    with chooser[1]:
        selected = TEMPLATES_BY_NAME[selected_name]
        st.markdown(_template_card(selected, selected=True), unsafe_allow_html=True)

    if selected.status == "blocked_missing_data":
        callout(
            "当前模板被 LAL 数据阻塞",
            f"{selected.name} 需要官方数据文件 {selected.lal_data_file}。当前环境未找到该文件，"
            "生成会真实报错，不会被替换成其他模板或伪造结果。",
            tone="blocked",
        )

    with st.form("waveform_generation_form", border=True):
        st.markdown("**源参数**")
        row = st.columns(4)
        mass1 = row[0].number_input(
            "主黑洞质量 m1 [M☉]", min_value=1e-4, value=DEFAULTS["mass1"], step=None,
            format="%.6g", key="wf_m1",
        )
        mass2 = row[1].number_input(
            "次黑洞质量 m2 [M☉]", min_value=1e-4, value=DEFAULTS["mass2"], step=None,
            format="%.6g", key="wf_m2",
        )
        distance = row[2].number_input(
            "光度距离 D_L [Mpc]", min_value=1e-4, value=DEFAULTS["distance"], step=None,
            format="%.6g", key="wf_distance",
        )
        inclination_deg = row[3].number_input(
            "倾角 iota [deg]", min_value=0.0, max_value=180.0, value=DEFAULTS["inclination_deg"],
            step=1.0, format="%.2f", key="wf_inclination",
        )

        spin1x = spin1y = spin1z = 0.0
        spin2x = spin2y = spin2z = 0.0
        phase_deg = 0.0
        with st.expander(f"自旋与相位（{SPIN_MODE_LABELS.get(selected.spin_mode, selected.spin_mode)}）", expanded=False):
            if selected.spin_mode == "none":
                st.caption(
                    f"{selected.name} 是非自旋 LAL 模板；自旋分量固定为零。"
                )
            elif selected.spin_mode == "aligned":
                st.caption("此模板只接受对齐自旋 z 分量；x/y 分量固定为零。")
                spin_cols = st.columns(2)
                spin1z = spin_cols[0].number_input(
                    "spin1z (χ₁z)", min_value=-1.0, max_value=1.0, value=0.0,
                    step=0.01, format="%.4f", key="wf_spin1z",
                )
                spin2z = spin_cols[1].number_input(
                    "spin2z (χ₂z)", min_value=-1.0, max_value=1.0, value=0.0,
                    step=0.01, format="%.4f", key="wf_spin2z",
                )
            else:
                st.caption("此模板接受三维自旋分量（进动）；总自旋大小必须满足 |χ| ≤ 1。")
                first = st.columns(3)
                spin1x = first[0].number_input(
                    "spin1x (χ₁x)", min_value=-1.0, max_value=1.0, value=0.0,
                    step=0.01, format="%.4f", key="wf_spin1x",
                )
                spin1y = first[1].number_input(
                    "spin1y (χ₁y)", min_value=-1.0, max_value=1.0, value=0.0,
                    step=0.01, format="%.4f", key="wf_spin1y",
                )
                spin1z = first[2].number_input(
                    "spin1z (χ₁z)", min_value=-1.0, max_value=1.0, value=0.0,
                    step=0.01, format="%.4f", key="wf_spin1z",
                )
                second = st.columns(3)
                spin2x = second[0].number_input(
                    "spin2x (χ₂x)", min_value=-1.0, max_value=1.0, value=0.0,
                    step=0.01, format="%.4f", key="wf_spin2x",
                )
                spin2y = second[1].number_input(
                    "spin2y (χ₂y)", min_value=-1.0, max_value=1.0, value=0.0,
                    step=0.01, format="%.4f", key="wf_spin2y",
                )
                spin2z = second[2].number_input(
                    "spin2z (χ₂z)", min_value=-1.0, max_value=1.0, value=0.0,
                    step=0.01, format="%.4f", key="wf_spin2z",
                )
            phase_deg = st.number_input(
                "并合相位 φ_c [deg]", min_value=-360.0, max_value=360.0,
                value=DEFAULTS["phase_deg"], step=1.0, format="%.2f", key="wf_phase",
            )

        with st.expander("频率与分析网格", expanded=True):
            grid_cols = st.columns(3)
            f_lower = grid_cols[0].number_input(
                "f_lower [Hz]", min_value=1e-12, value=DEFAULTS["f_lower"], step=None,
                format="%.6g", key="wf_f_lower",
            )
            f_final = grid_cols[1].number_input(
                "f_final [Hz]", min_value=1e-12, value=DEFAULTS["f_final"], step=None,
                format="%.6g", key="wf_f_final",
            )
            delta_f = grid_cols[2].number_input(
                "delta_f [Hz]", min_value=1e-15, value=DEFAULTS["delta_f"], step=None,
                format="%.6g", key="wf_delta_f",
            )
            st.caption(
                "时间总长度 T = 1/delta_f；有效频带为 [f_lower, f_final]。"
                "f_final 大于 PN 旋近模板的 ISCO 估计时，结果会附带适用性警告。"
            )
            full_imr = st.checkbox(
                "IMR/EOB 频率扩展（至少 4×f_ISCO）",
                value=True,
                key="wf_full_imr",
                disabled=selected.category == "PN",
                help=(
                    "这是系统的频率扩展策略：IMR/EOB 模板提交时使用 "
                    "f_final = max(输入值, 4×f_ISCO)。它用于把频带延伸到并合/铃宕附近，"
                    "不是‘所有模板都完整包含铃宕’的物理保证；实际覆盖仍取决于模板和参数。"
                    "PN 模板是旋近近似，不自动扩展。"
                ),
            )
            if selected.category in {"IMR", "EOB"} and full_imr:
                effective_f_final = max(
                    _fit(f_final), 4.0 * f_isco_hz(_fit(mass1) + _fit(mass2))
                )
                st.caption(
                    f"频率扩展策略已启用：提交时 f_final = {effective_f_final:.6g} Hz"
                    f"（当前输入 {_fit(f_final):.6g} Hz，4×f_ISCO 下限）。"
                    "这只是系统的频率扩展策略，不等于所有模板都已完整覆盖铃宕；模板适用性和参数范围仍需检查。"
                )

        with st.expander("数值采样设置", expanded=False):
            sampling_cols = st.columns(2)
            nyquist_factor = sampling_cols[0].selectbox(
                "Nyquist 采样倍率",
                options=[2, 4, 8, 16],
                index=0,
                key="wf_nyquist_factor",
                help="时间网格 Nyquist 频率约为该倍率乘以 f_final；数值越大，时间采样越细。",
            )
            adaptive = sampling_cols[1].checkbox(
                "允许 SEOBNRv4 自动提高采样倍率（最高 16×）",
                value=True,
                key="wf_adaptive",
            )
            st.caption(
                "频率间隔由 FFT 决定；时间步长不是独立输入，而是由 "
                "delta_f、f_final 和 Nyquist 倍率共同推导，保证频域/时域网格自洽。"
            )

        compare_options = [item.name for item in TEMPLATES if item.name != selected_name]
        existing_compare = st.session_state.get("wf_compare_templates", []) or []
        valid_compare = [name for name in existing_compare if name in compare_options]
        if valid_compare != existing_compare:
            st.session_state["wf_compare_templates"] = valid_compare
        with st.expander("多模板比较（可选）", expanded=False):
            compare_selected = st.multiselect(
                "额外比较模板",
                options=compare_options,
                format_func=lambda name: f"{TEMPLATES_BY_NAME[name].category} · {name}",
                key="wf_compare_templates",
                help="与当前模板使用相同源参数和统一频率网格；不支持相同条件的模板会明确跳过或失败。",
            )
            st.caption(
                "当前选中的模板始终参与比较。若自旋条件不兼容、SEOBNRv4_ROM 缺少 LAL 数据或生成失败，"
                "不会伪造结果，而会在比较表中列出原因。"
            )

        submitted = st.form_submit_button("生成波形", type="primary", width="content")

    result = st.session_state.get(RESULT_KEY)
    if submitted:
        st.session_state.pop(RESULT_KEY, None)
        st.session_state.pop(SAVED_RUN_KEY, None)
        st.session_state.pop(COMPARISON_KEY, None)
        invalidate_after_waveform()
        required_values = {
            "m1": mass1,
            "m2": mass2,
            "D_L": distance,
            "iota": inclination_deg,
            "f_lower": f_lower,
            "f_final": f_final,
            "delta_f": delta_f,
            "phase": phase_deg,
        }
        missing = [label for label, value in required_values.items() if value is None]
        if missing:
            st.error("以下参数为空或无效：" + "、".join(missing))
        else:
            try:
                f_final_used = _fit(f_final)
                if full_imr and selected.category in {"IMR", "EOB"}:
                    f_final_used = max(
                        f_final_used, 4.0 * f_isco_hz(_fit(mass1) + _fit(mass2))
                    )
                grid = WaveformGrid(
                    f_lower_hz=_fit(f_lower),
                    f_final_hz=f_final_used,
                    delta_f_hz=_fit(delta_f),
                    nyquist_factor=int(nyquist_factor),
                )
                params = BinaryParameters(
                    mass1_msun=_fit(mass1),
                    mass2_msun=_fit(mass2),
                    distance_mpc=_fit(distance),
                    inclination_rad=math.radians(_fit(inclination_deg)),
                    coa_phase_rad=math.radians(_fit(phase_deg)),
                    spin1x=0.0 if selected.spin_mode != "full" else _fit(spin1x),
                    spin1y=0.0 if selected.spin_mode != "full" else _fit(spin1y),
                    spin1z=0.0 if selected.spin_mode == "none" else _fit(spin1z),
                    spin2x=0.0 if selected.spin_mode != "full" else _fit(spin2x),
                    spin2y=0.0 if selected.spin_mode != "full" else _fit(spin2y),
                    spin2z=0.0 if selected.spin_mode == "none" else _fit(spin2z),
                )
                request = WaveformRequest(
                    template=selected_name,
                    parameters=params,
                    grid=grid,
                    allow_adaptive_sampling=bool(adaptive),
                    max_nyquist_factor=16,
                )
                with st.spinner("正在调用 PyCBC/LALSuite 生成并转换波形..."):
                    result = generate_waveform(request)
                st.session_state[RESULT_KEY] = result
                st.session_state[WAVEFORM_BAND_POLICY_KEY] = WAVEFORM_BAND_POLICY_VERSION
                st.session_state.pop(SAVED_RUN_KEY, None)
                if compare_selected:
                    with st.spinner("正在按同一参数与网格生成比较模板..."):
                        comparison = compare_templates(
                            request,
                            [selected_name, *compare_selected],
                            precomputed={selected_name: result},
                        )
                    st.session_state[COMPARISON_KEY] = comparison
            except WaveformError as exc:
                st.error(str(exc))
                result = None
            except Exception as exc:
                st.error(f"生成失败：{type(exc).__name__}: {exc}")
                result = None

    if result is None:
        callout(
            "尚未生成波形",
            "选择模板、填写参数并提交后会显示真实的复数频域波形、原生/转换时域波形、警告与下载数据。"
            "本页不会在未计算时显示占位曲线。",
            tone="info",
        )
    else:
        _render_result(ctx, result)
        _render_comparison(st.session_state.get(COMPARISON_KEY))

    _render_catalog_expander()
