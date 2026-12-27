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
from ui.plots import UNLENSED_COLOR, LENSED_COLOR, base_layout
from ui.session_state import invalidate_after_lensing, invalidate_lens_and_downstream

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
        st.caption(
            "无量纲频率、Eq. (17) 解析放大因子、时间延迟和 PyCBC 共轭约定见上方"
            "“理论基础与计算公式”。计算诊断会逐频点记录 exact / mpmath / geometric 分支。"
        )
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
        "SIS 定义与波动光学背景见 Takahashi & Nakamura (2003), ApJ 595, 1039, §2.2, Eq. (19) "
        "([DOI](https://doi.org/10.1086/377430), [arXiv](https://arxiv.org/abs/astro-ph/0305055))；"
        "解析级数采用 Matsunaga & Yamamoto (2006), JCAP 01, 023 "
        "([DOI](https://doi.org/10.1088/1475-7516/2006/01/023), [arXiv](https://arxiv.org/abs/astro-ph/0601701))。"
    )
    if float(y) >= 1.0:
        st.warning(
            "SIS y≥1：几何光学下只有单个外像，2y t_E 不是实际双像时间延迟；"
            "σ_v 可能无法由双像/条纹信息恢复。结果页将显示单像状态和 FFT 时间窗检查。"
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


def _render_point_mass_theory() -> None:
    """Explain the wave-optics calculation without hiding its engineering choices."""
    st.markdown(
        "**点质量透镜**采用 Takahashi & Nakamura (2003), *ApJ* 595, 1039, "
        "§2.1 的波动光学解析解，Eq. (17)。本页不调用衍射积分数值积分；"
        "解析式计算使用 Gamma 函数、Kummer 级数和轴上解，另以 mpmath 高精度解析解"
        "作为准确性基准。原文：[DOI](https://doi.org/10.1086/377430) / "
        "[arXiv:astro-ph/0305055](https://arxiv.org/abs/astro-ph/0305055)。"
    )
    st.markdown("#### 1. 无量纲频率与源位置")
    st.latex(
        r"w=\frac{8\pi G M_{Lz} f}{c^3},\qquad M_{Lz}=M_L(1+z_L),"
        r"\qquad y=\frac{\beta}{\theta_E}"
    )
    st.latex(
        r"x_m=\frac{y+\sqrt{y^2+4}}{2},\qquad "
        r"\phi_m(y)=\frac{(x_m-y)^2}{2}-\ln x_m"
    )
    st.markdown(
        r"""
其中 $M_L$ 是透镜质量（输入单位 $M_\odot$），$z_L$ 是透镜红移（无量纲），
$M_{Lz}$ 是红移质量（$M_\odot$），$f$ 是观测频率（Hz），$w$ 是无量纲频率，
$y$ 是源在爱因斯坦半径单位下的位置（无量纲）。常数
$G M_\odot/c^3 = 4.925490947\times10^{-6}\,\mathrm{s}$。
$y=0$ 时 ${}_1F_1(\ldots)=1$，使用连续有限的轴上解析解。
"""
    )

    st.markdown("#### 2. 波动光学放大因子：T&N (2003), Eq. (17)")
    st.latex(
        r"F_{\mathrm{TN}}(w,y)=e^{\frac{\pi w}{4}}"
        r"\exp\!\left[\frac{iw}{2}\left(\ln\frac{w}{2}-2\phi_m(y)\right)\right]"
        r"\Gamma\!\left(1-\frac{iw}{2}\right)"
        r"\left.{}_1F_1\!\left(\frac{iw}{2},1;\frac{iwy^2}{2}\right)\right."
    )
    st.markdown(
        r"""
$\Gamma$ 为 Gamma 函数，${}_1F_1$ 为合流超几何函数（Kummer 函数）；
该式是 Eq. (17) 的解析形式，适用于全部 $w>0$ 和 $y\ge0$。
本项目的快速实现使用双精度 Kummer 级数，数值不可靠时回退到 mpmath 80 位解析解，
而不是直接改用几何光学。
"""
    )

    st.markdown("#### 3. 时间延迟与高频极限：T&N (2003), Eq. (18)")
    st.latex(
        r"\Delta t_d=\frac{4GM_{Lz}}{c^3}\left["
        r"\frac{y\sqrt{y^2+4}}{2}+"
        r"\ln\frac{\sqrt{y^2+4}+y}{\sqrt{y^2+4}-y}\right]"
    )
    st.latex(
        r"\mu_\pm=\frac12\pm\frac{y^2+2}{2y\sqrt{y^2+4}},\qquad "
        r"F_{\mathrm{geo}}^{\mathrm{TN}}"
        r"=|\mu_+|^{1/2}-i|\mu_-|^{1/2}e^{i w\tau(y)}"
    )
    st.markdown(
        r"""
$\Delta t_d$ 是双像时间延迟（s），$\mu_\pm$ 是有符号几何像放大率，
$\tau(y)$ 是方括号内的无量纲组合。Eq. (18) 只是 Eq. (17) 的高频几何极限，
不是本页的默认波动光学计算。
"""
    )

    st.markdown("#### 4. PyCBC 傅里叶约定与透镜化波形")
    st.latex(
        r"F_{\mathrm{PyCBC}}(f)=F_{\mathrm{TN}}(w,y)^*"
    )
    st.latex(
        r"\tilde h_{L,+}(f)=F_{\mathrm{PyCBC}}(f)\tilde h_+(f),"
        r"\qquad"
        r"\tilde h_{L,\times}(f)=F_{\mathrm{PyCBC}}(f)\tilde h_\times(f)"
    )
    st.markdown(
        r"""
T&N Eq. (9) 定义 $F=\tilde\phi_L/\tilde\phi$，因此透镜化波形的频域关系为
$\tilde h_L=F\tilde h$。PyCBC 对正时间延迟使用 $e^{-2\pi if\Delta t}$；
T&N Eq. (10)/(11) 使用相反的指数符号 $e^{+2\pi ift_d}$，因此本项目对
Eq. (17) 取复共轭。这是本项目与 PyCBC 对接的符号约定，不是 T&N 新增的独立公式。
放大因子乘以频域两个偏振的有效频带，再按 PyCBC 网格逆变换到时域。
复共轭及第二像到达方向由 `tests/test_point_mass_lens.py` 中的真实时域测试验证。
"""
    )

    st.markdown("#### 5. 参数与单位")
    st.markdown(
        r"""
| 符号 | 含义 | 单位/约定 |
|---|---|---|
| $M_L$ | 透镜质量 | $M_\odot$ |
| $z_L$ | 透镜红移 | 无量纲 |
| $M_{Lz}$ | 红移质量 $M_L(1+z_L)$ | $M_\odot$ |
| $f$ | 观测引力波频率 | Hz |
| $w$ | 无量纲频率 | 无量纲 |
| $y$ | 源位置 $\beta/\theta_E$ | 无量纲 |
| $x_m$ | 主像位置 | 爱因斯坦半径单位 |
| $\phi_m$ | Fermat 势常数 | 无量纲 |
| $\Gamma,\,{}_1F_1$ | Gamma 函数与 Kummer 函数 | 无量纲 |
| $F$ | 复放大因子 | 无量纲 |
| $\mu_\pm$ | 几何像有符号放大率 | 无量纲 |
| $\Delta t_d$ | 双像时间延迟 | s |
| $h_{+,\times}$ | 引力波应变 | 无量纲 |
"""
    )

    st.markdown(
        r"""
**工程数值参数（不是 T&N 的物理判据）**：Kummer 级数最大项阈值 $10^{10}$、
中止阈值 $10^{14}$；高频几何分支仅在 Kummer 级数不可靠且 $w>300$、
$w y^2>1000$ 时使用；其余数值困难点使用 mpmath 80 位 Eq. (17) 回退。
这些阈值是经测试标定的数值工程参数，页面诊断会逐频点列出实际分支。
"""
    )
    st.markdown(
        "**本页 SIS 部分的文献**：SIS 透镜定义与波动光学约定见 Takahashi & Nakamura "
        "(2003), *ApJ* 595, 1039, §2.2；解析级数采用 Matsunaga & Yamamoto (2006), "
        "*JCAP* 01, 023。参考链接：[T&N DOI](https://doi.org/10.1086/377430) / "
        "[T&N arXiv](https://arxiv.org/abs/astro-ph/0305055)；"
        "[M&Y DOI](https://doi.org/10.1088/1475-7516/2006/01/023) / "
        "[M&Y arXiv](https://arxiv.org/abs/astro-ph/0601701)。"
    )


def _render_sis_timing(lensed) -> None:
    diagnostics = lensed.diagnostics
    if "sis_two_images" not in diagnostics:
        return
    two_images = bool(diagnostics["sis_two_images"])
    alias = bool(diagnostics["sis_alias_risk"])
    resolved = diagnostics.get("sis_fringe_resolved")
    messages = diagnostics.get("sis_timing_messages", [])
    st.markdown("**SIS 时间延迟与 FFT 采样检查**")
    rows = [
        {"检查项": "几何像结构", "值": "双像（y<1）" if two_images else "单像（y≥1，无第二像）"},
        {"检查项": "t_E [s]", "值": f"{diagnostics.get('sis_time_scale_seconds', float('nan')):.6g}"},
        {"检查项": "T_FFT = 1/Δf [s]", "值": f"{diagnostics.get('sis_fft_duration_seconds', float('nan')):.6g}"},
        {
            "检查项": "形式 Δt = 2y t_E [s]",
            "值": f"{diagnostics['sis_time_delay_seconds']:.6g}" if two_images else "不适用（无第二像）",
        },
        {
            "检查项": "Δf_fringe = 1/Δt [Hz]",
            "值": f"{diagnostics['sis_fringe_spacing_hz']:.6g}" if two_images else "不适用",
        },
        {"检查项": "有效频率采样 Δf_eff [Hz]", "值": f"{diagnostics.get('sis_effective_delta_f_hz', float('nan')):.6g}"},
        {"检查项": "混叠风险", "值": "是" if alias else "否"},
        {
            "检查项": "条纹分辨率",
            "值": "可分辨" if resolved is True else ("不足" if resolved is False else "不适用"),
        },
    ]
    st.dataframe(rows, hide_index=True)
    if alias:
        st.error("SIS 时间延迟混叠：" + " ".join(messages))
    elif resolved is False:
        st.warning("SIS 频率条纹分辨不足：" + " ".join(messages))
    elif not two_images:
        st.info(" ".join(messages))
    st.caption(
        "判据：Δt≥T_FFT 为混叠风险；有效频率采样需至少每条纹两个采样点，"
        "即 Δf_eff≤0.5/Δt。y≥1 时只显示单像，不把 2y t_E 显示为实际双像时间延迟。"
    )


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
                   line=dict(color=UNLENSED_COLOR, width=1.1, dash="dash"))
    )
    fig.add_trace(
        go.Scatter(x=frequencies, y=np.abs(lensed_hp), mode="lines", name="透镜化 |h₊|",
                   line=dict(color=LENSED_COLOR, width=1.4))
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
            name="未透镜 h₊(t)", line=dict(color=UNLENSED_COLOR, width=1.0, dash="dash"),
        )
    )
    fig.add_trace(
        go.Scatter(
            x=lensed.times_s[lensed_mask], y=lensed.hp_td[lensed_mask], mode="lines",
            name="透镜化 h₊(t)", line=dict(color=LENSED_COLOR, width=1.2),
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
        for key in (
            "theta_e_rad",
            "time_scale_seconds",
            "max_series_term",
            "exact_w_limit",
            "max_kummer_term",
            "geometric_min_w",
            "geometric_min_w_y2",
            "mpmath_dps",
        ):
            if key in lensed.diagnostics:
                value = lensed.diagnostics[key]
                rows.append({"诊断项": key, "值": f"{value:.6g}" if isinstance(value, (int, float)) else str(value)})
        fallback = lensed.diagnostics.get("geometric_fallback_frequencies_hz", [])
        mpmath_fallback = lensed.diagnostics.get("mpmath_fallback_frequencies_hz", [])
        rows.append({"诊断项": "几何光学回退频点数", "值": str(len(fallback))})
        rows.append({"诊断项": "mpmath 回退频点数", "值": str(len(mpmath_fallback))})
        rule = lensed.diagnostics.get("branch_rule")
        if rule:
            rows.append({"诊断项": "分支规则", "值": str(rule)})
        st.dataframe(rows, hide_index=True)
        if fallback:
            if lensed.lens_name == "point_mass":
                st.warning(
                    f"有 {len(fallback)} 个频点使用 T&N Eq. (18) 高频几何极限；"
                    "只有 Kummer 级数不可靠且 w>300、w y^2>1000 时才启用。"
                )
            else:
                st.warning(
                    f"有 {len(fallback)} 个频点使用 SIS 高 w 几何极限；逐点分支见上表。"
                )
        if mpmath_fallback:
            st.caption(
                f"有 {len(mpmath_fallback)} 个频点使用 mpmath 80 位 T&N Eq. (17) 回退；"
                "这些点仍属于波动光学解析解。"
            )
        st.caption(
            "点质量透镜主计算为 T&N Eq. (17)：Kummer 级数可靠时使用 exact，数值困难时使用 "
            "mpmath；Eq. (18) 仅在受控高频、非焦散区域作为加速极限使用。"
            "SIS：自洽的 Matsunaga-Yamamoto 级数在 w≤50 使用，高 w 使用 SIS 几何极限。"
        )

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
        geometry = [
            {"几何量": "爱因斯坦半径 θ_E [rad]", "值": f"{lens.einstein_radius_rad(params):.6g}"},
            {"几何量": "时间尺度 t_E [s]", "值": f"{lens.time_scale_seconds(params):.6g}"},
            {"几何量": "像放大率 μ₊", "值": f"{mu_plus:.6g}"},
        ]
        if params.source_position_y < 1.0:
            geometry.append({"几何量": "像放大率 μ₋", "值": f"{mu_minus:.6g}"})
            geometry.append(
                {"几何量": "像间时间延迟 [s]", "值": f"{lens.time_delay_seconds(params):.6g}"}
            )
        else:
            geometry.append({"几何量": "几何像结构", "值": "单像（y≥1），无第二像"})
            geometry.append({"几何量": "双像时间延迟 [s]", "值": "不适用"})
    if lensed.lens_name == "sis":
        _render_sis_timing(lensed)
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
    with st.expander("理论基础与计算公式", expanded=False):
        _render_point_mass_theory()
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
        on_change=invalidate_lens_and_downstream,
    )
    with st.form("lensing_form", border=True):
        st.markdown("**透镜参数**")
        params = _lens_parameters(kind)
        submitted = st.form_submit_button("计算 F(f) 并生成透镜化波形", type="primary", width="content")

    if submitted:
        st.session_state.pop(LENS_RESULT_KEY, None)
        st.session_state.pop(LENS_SAVED_KEY, None)
        invalidate_after_lensing()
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
