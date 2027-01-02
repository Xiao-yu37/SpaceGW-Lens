"""Page 05: real lens-parameter estimation with PSO, RT-PSO-BR and Bilby."""
from __future__ import annotations

import csv
import io
import json
import math

import numpy as np
import plotly.graph_objects as go
import streamlit as st

from core.context import AppContext
from core.estimation.problem import LensingEstimationProblem, build_lensing_problem
from core.estimation.pso import PSOConfig, run_pso, refine_local
from core.estimation.sampling import BilbyDynestyResult, run_bilby_dynesty
from core.waveform import BinaryParameters, WaveformGrid, WaveformRequest, generate_waveform
from ui.components import callout, page_header, section_header, stat_card
from ui.detector_controls import custom_detector_parameters, last_detector_choice
from ui.plots import LENSED_COLOR, SERIES_COLORS, base_layout
from ui.session_state import invalidate_estimation_result
from ui.theory_blocks import estimation_theory

RESULT_KEY = "estimation_last_result"
SAVED_KEY = "estimation_saved_run_id"
DEFAULT_SOURCE_KEY = "estimation_default_source"
WAVEFORM_SOURCE_KEY = "waveform_last_result"
LENS_RESULT_KEY = "lensing_last_result"

DEFAULT_SOURCE = {
    "template": "IMRPhenomD",
    "mass1": 3.0e4,
    "mass2": 3.0e4,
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
    return generate_waveform(
        WaveformRequest(DEFAULT_SOURCE["template"], params, grid, max_nyquist_factor=16)
    )


def _get_source(mode: str):
    if mode == "last_lens":
        lensed = st.session_state.get(LENS_RESULT_KEY)
        if lensed is None:
            raise ValueError("尚无透镜页结果；请先到 03 透镜模型模拟页计算，或选择独立模拟实验。")
        return lensed.unlensed, "上一步透镜结果的未透镜源"
    source = st.session_state.get(DEFAULT_SOURCE_KEY)
    if source is None:
        with st.spinner("正在生成参数估计默认 LISA 源..."):
            source = _default_source()
        st.session_state[DEFAULT_SOURCE_KEY] = source
    return source, "默认 LISA 源（IMRPhenomD, 3e4+3e4 M☉，D_L=6608 Mpc）"


def _source_line(source, source_label: str) -> None:
    params = source.parameters
    st.markdown(
        f"""<div class="sgw-card" style="margin-bottom:.7rem;">
        <div class="sgw-kicker">Injection source</div>
        <p><strong>{source_label}</strong> · {source.template} · m1={params.mass1_msun:.4g} M☉,
        m2={params.mass2_msun:.4g} M☉, D_L={params.distance_mpc:.4g} Mpc</p>
        </div>""",
        unsafe_allow_html=True,
    )


def _convergence_figure(histories: dict[str, tuple[float, ...]]) -> go.Figure:
    fig = go.Figure()
    colors = {"PSO": SERIES_COLORS[0], "RT-PSO-BR": SERIES_COLORS[1]}
    for name, history in histories.items():
        fig.add_trace(
            go.Scatter(
                x=np.arange(len(history)), y=history, mode="lines", name=name,
                line=dict(color=colors.get(name, "#82baf2"), width=1.4),
            )
        )
    base_layout(fig, "迭代次数", "当前最优 χ²", y_log=True)
    return fig


def _posterior_figure(bilby: BilbyDynestyResult, problem: LensingEstimationProblem) -> go.Figure:
    names = problem.parameter_names
    fig = go.Figure(
        go.Scatter(
            x=bilby.samples[:, 0], y=bilby.samples[:, 1], mode="markers",
            marker=dict(size=5, color=np.abs(bilby.samples[:, 0]), colorscale="Teal", opacity=0.65),
            name="Dynesty posterior samples",
            hovertemplate=f"{names[0]}=%{{x:.5g}}<br>{names[1]}=%{{y:.5g}}<extra></extra>",
        )
    )
    true = problem.true_vector
    fig.add_trace(
        go.Scatter(
            x=[true[0]], y=[true[1]], mode="markers", name="注入真值",
            marker=dict(size=12, symbol="x", color="#ff9a86", line=dict(width=2)),
        )
    )
    base_layout(fig, names[0], names[1])
    return fig


def _physical_rows(problem: LensingEstimationProblem, result: BilbyDynestyResult) -> list[dict[str, str]]:
    rows = []
    for index, parameter in enumerate(problem.search_parameters):
        rows.append(
            {
                "参数": parameter.label,
                "注入真值": f"{parameter.truth:.6g}",
                "后验中位数": f"{parameter.from_search(result.median[index]):.6g}",
                "16%": f"{parameter.from_search(result.lower[index]):.6g}",
                "84%": f"{parameter.from_search(result.upper[index]):.6g}",
            }
        )
    return rows


def _run_pso_for_problem(problem: LensingEstimationProblem, name: str, particles: int, iterations: int, seed: int):
    if name == "PSO":
        config = PSOConfig(particles=particles, iterations=iterations, topology="global", reflection=False, seed=seed)
    else:
        config = PSOConfig(particles=particles, iterations=iterations, topology="ring", reflection=True, seed=seed)
    raw = run_pso(lambda vector: problem.chi2(vector), problem.bounds, config=config)
    refined = refine_local(lambda vector: problem.chi2(vector), raw.best_vector, problem.bounds)
    return raw, refined, config


def _render_sis_timing(problem: LensingEstimationProblem) -> None:
    timing = problem.timing_diagnostics
    if not timing:
        return
    messages = timing.get("sis_timing_messages", [])
    if messages:
        if timing.get("sis_alias_risk") or timing.get("sis_fringe_resolved") is False:
            st.error(" ".join(messages))
        else:
            st.warning(" ".join(messages))
    rows = [
        {"检查项": "几何像结构", "值": "双像（y<1）" if timing.get("sis_two_images") else "单像（y≥1）"},
        {"检查项": "T_FFT = 1/Δf [s]", "值": f"{timing.get('sis_fft_duration_seconds', float('nan')):.6g}"},
        {
            "检查项": "形式 Δt = 2y t_E [s]",
            "值": (
                f"{timing['sis_time_delay_seconds']:.6g}"
                if timing.get("sis_time_delay_seconds") is not None
                else "不适用（无第二像）"
            ),
        },
        {
            "检查项": "Δf_fringe = 1/Δt [Hz]",
            "值": (
                f"{timing['sis_fringe_spacing_hz']:.6g}"
                if timing.get("sis_fringe_spacing_hz") is not None
                else "不适用"
            ),
        },
        {"检查项": "有效频率采样 Δf_eff [Hz]", "值": f"{timing.get('sis_effective_delta_f_hz', float('nan')):.6g}"},
        {"检查项": "搜索中的无效候选", "值": "χ² 置为 1e30（存在混叠/条纹不可分辨时）"},
    ]
    st.dataframe(rows, hide_index=True)


def _render_pso(problem, results: dict) -> None:
    rows = []
    histories = {}
    for name, data in results.items():
        raw, refined = data["raw"], data["refined"]
        histories[name] = tuple(np.maximum(np.asarray(raw.history, dtype=float), 1e-12))
        params = problem.lens_parameters_from_vector(refined.vector)
        raw_params = problem.lens_parameters_from_vector(raw.best_vector)
        true_scale = (
            problem.true_parameters.mass_lens_msun
            if problem.lens_kind == "point_mass"
            else problem.true_parameters.sigma_v_kms
        )
        recovered_scale = params.mass_lens_msun if problem.lens_kind == "point_mass" else params.sigma_v_kms
        bounds = np.asarray(problem.bounds, dtype=float)
        spans = bounds[:, 1] - bounds[:, 0]
        hit_boundary = [
            parameter.label
            for index, parameter in enumerate(problem.search_parameters)
            if abs(refined.vector[index] - bounds[index, 0]) <= 1e-5 * spans[index]
            or abs(refined.vector[index] - bounds[index, 1]) <= 1e-5 * spans[index]
        ]
        config = data["config"]
        rows.append(
            {
                "算法": name,
                "种子": config.seed,
                "粒子/迭代": f"{config.particles}/{config.iterations}",
                "原始最优 χ²": f"{raw.best_objective:.6g}",
                "精修后 χ²": f"{refined.objective:.6g}",
                "真值尺度": f"{true_scale:.6g}",
                "恢复尺度": f"{recovered_scale:.6g}",
                "尺度相对误差": f"{100.0 * (recovered_scale - true_scale) / true_scale:.3g}%",
                "真值 y": f"{problem.true_parameters.source_position_y:.6g}",
                "恢复 y": f"{params.source_position_y:.6g}",
                "y 相对误差": f"{100.0 * (params.source_position_y - problem.true_parameters.source_position_y) / problem.true_parameters.source_position_y:.3g}%",
                "边界命中": "、".join(hit_boundary) if hit_boundary else "—",
                "评估次数": str(raw.evaluations),
                "耗时 [s]": f"{raw.elapsed_seconds:.2f}",
                "局部精修": "成功" if refined.success else "失败",
            }
        )
    st.dataframe(rows, hide_index=True)
    st.caption(
        "PSO 使用全局最优 + 边界截断；RT-PSO-BR 使用环形邻域 + 反射边界。两者使用相同粒子数、迭代数和种子。"
        "表中同时给出真值、恢复值、相对误差、边界命中和局部精修状态；原始 PSO 结果也保留在表中。"
    )
    fig = _convergence_figure(histories)
    st.plotly_chart(fig, width="stretch", theme=None, key="estimation_pso_convergence", config={"displaylogo": False})
    st.caption("纵轴为当前最优 χ² 的对数；真值处无噪声时 χ²=0。")
    for name, data in results.items():
        refined = data["refined"]
        params = problem.lens_parameters_from_vector(refined.vector)
        cards = st.columns(3)
        with cards[0]:
            if problem.lens_kind == "point_mass":
                stat_card(f"{name} 恢复质量", f"{params.mass_lens_msun:.5g} M☉", "局部精修后")
            else:
                stat_card(f"{name} 恢复 σ_v", f"{params.sigma_v_kms:.5g} km/s", "局部精修后")
        with cards[1]:
            stat_card("恢复 y", f"{params.source_position_y:.5g}", f"真值 {problem.true_parameters.source_position_y:.5g}")
        with cards[2]:
            stat_card("χ²", f"{refined.objective:.5g}", "局部精修后")


def _render_pso_repeats(problem: LensingEstimationProblem, repeats: dict) -> None:
    records = []
    for name, runs in repeats.items():
        for run in runs:
            params = problem.lens_parameters_from_vector(run["refined_vector"])
            scale = params.mass_lens_msun if problem.lens_kind == "point_mass" else params.sigma_v_kms
            records.append(
                {
                    "算法": name,
                    "重复": int(run["repeat_index"]) + 1,
                    "种子": int(run["seed"]),
                    "精修 χ²": float(run["refined_chi2"]),
                    "尺度恢复值": float(scale),
                    "y 恢复值": float(params.source_position_y),
                    "评估次数": int(run["evaluations"]),
                    "耗时 [s]": float(run["elapsed_seconds"]),
                    "精修成功": bool(run["refined_success"]),
                }
            )
    st.markdown("#### PSO / RT-PSO-BR 重复实验")
    st.caption(
        "每次重复独立初始化；种子为 pso_seed + 重复编号，粒子数、迭代数和边界相同。"
        "重复统计仅描述当前预算下的波动，不替代后验采样。"
    )
    st.dataframe(records, hide_index=True)

    scale_label = "M_L [M☉]" if problem.lens_kind == "point_mass" else "σ_v [km/s]"
    true_scale = (
        problem.true_parameters.mass_lens_msun
        if problem.lens_kind == "point_mass"
        else problem.true_parameters.sigma_v_kms
    )
    stats = []
    for name, runs in repeats.items():
        scaled = [record["尺度恢复值"] for record in records if record["算法"] == name]
        chi2 = [record["精修 χ²"] for record in records if record["算法"] == name]
        ys = [record["y 恢复值"] for record in records if record["算法"] == name]
        stats.append(
            {
                "算法": name,
                "重复次数": len(runs),
                "χ² 均值": float(np.mean(chi2)),
                "χ² 标准差": float(np.std(chi2, ddof=0)),
                "尺度均值": float(np.mean(scaled)),
                "尺度标准差": float(np.std(scaled, ddof=0)),
                "尺度中位数": float(np.median(scaled)),
                "y 均值": float(np.mean(ys)),
                "y 标准差": float(np.std(ys, ddof=0)),
            }
        )
    st.dataframe(stats, hide_index=True)

    fig = go.Figure()
    for name in repeats:
        scaled = [record["尺度恢复值"] for record in records if record["算法"] == name]
        fig.add_trace(go.Box(y=scaled, name=name, boxmean=True))
    fig.add_hline(y=true_scale, line_dash="dash", line_color=LENSED_COLOR, annotation_text="真值")
    base_layout(fig, "算法", f"{scale_label} 恢复值")
    st.plotly_chart(fig, width="stretch", theme=None, key="estimation_pso_repeats_box", config={"displaylogo": False})

    buffer = io.StringIO()
    buffer.write("\ufeff")
    writer = csv.DictWriter(buffer, fieldnames=list(records[0].keys()))
    writer.writeheader()
    writer.writerows(records)
    st.download_button(
        "下载重复实验 CSV",
        data=buffer.getvalue().encode("utf-8-sig"),
        file_name="spacegw_lens_pso_repeats.csv",
        mime="text/csv",
        key="download_pso_repeats",
    )


def _render_bilby(problem, result: BilbyDynestyResult) -> None:
    cards = st.columns(4)
    with cards[0]:
        stat_card("后验样本", str(result.n_samples), "Bilby + Dynesty")
    with cards[1]:
        stat_card("log 证据", f"{result.log_evidence:.4g}", f"± {result.log_evidence_err:.2g}")
    with cards[2]:
        stat_card("log Bayes factor", f"{result.log_bayes_factor:.4g}", "相对噪声假设")
    with cards[3]:
        stat_card("采样耗时", f"{result.elapsed_seconds:.1f} s", f"nlive={result.nlive}, dlogz={result.dlogz}")
    st.dataframe(_physical_rows(problem, result), hide_index=True)
    st.plotly_chart(
        _posterior_figure(result, problem), width="stretch", theme=None,
        key="estimation_bilby_posterior", config={"displaylogo": False},
    )
    st.caption(
        "二维后验散点来自真实的 Bilby 自定义似然与 Dynesty 嵌套采样。"
        "先验在 log10(M_L) 或 log10(σ_v) 以及 y 上均匀；图中坐标为搜索坐标。"
        "自动模式采用固定的低预算；完整模式提高 nlive 并减小 dlogz；自定义模式使用输入值。"
    )


def _save_result(ctx: AppContext, run_payload: dict, name: str) -> str:
    store = ctx.run_store
    run = store.create(
        module="estimation",
        name=name,
        description="Lens-parameter injection-recovery result",
        config={
            "algorithm": run_payload["algorithm"],
            "problem": run_payload["problem_summary"],
            "budget": run_payload["budget"],
            "true_vector": np.asarray(run_payload["true_vector"]).tolist(),
        },
        tags=("estimation", run_payload["algorithm"], run_payload["problem_summary"]["lens_kind"]),
    )
    store.set_status(run.run_id, "running")
    store.save_json_artifact(
        run.run_id, "estimation.json", {
            "problem": run_payload["problem_summary"],
            "budget": run_payload["budget"],
            "true_vector": np.asarray(run_payload["true_vector"]).tolist(),
            "pso": run_payload.get("pso", {}),
            "bilby": run_payload.get("bilby_meta"),
        }, kind="json", description="Problem, truth, budget and summary results",
    )
    npz_payload = {"true_vector": np.asarray(run_payload["true_vector"], dtype=float)}
    if run_payload.get("bilby_samples") is not None:
        npz_payload["bilby_samples"] = np.asarray(run_payload["bilby_samples"], dtype=float)
    if run_payload.get("pso_histories"):
        for key, history in run_payload["pso_histories"].items():
            npz_payload[f"pso_history_{key.replace('-', '_')}"] = np.asarray(history, dtype=float)
    buffer = io.BytesIO()
    np.savez_compressed(buffer, **npz_payload)
    store.save_bytes_artifact(
        run.run_id, "estimation.npz", buffer.getvalue(), kind="npz",
        description="Posterior samples, PSO convergence histories and truth vector",
    )
    return store.set_status(run.run_id, "completed").run_id


def render(ctx: AppContext) -> None:
    page_header(
        "MODULE 05 · ESTIMATION",
        "参数估计",
        "固定未透镜源波形、探测器 PSD 与频率网格，对透镜尺度参数和源位置 y 进行二维搜索。"
        "PSO、RT-PSO-BR 与 Bilby+Dynesty 都使用同一注入和同一似然定义。",
        badge_text="阶段 6 · 真实注入—恢复",
        badge_tone="ok",
    )
    callout(
        "第一版估计范围",
        "只估计透镜参数（点质量 M_L 或 SIS 的 σ_v，以及 y）；源参数、透镜红移和 SIS 距离固定。"
        "PSO/RT-PSO-BR 在相同预算下比较并做有界局部精修；Bilby+Dynesty 给出后验样本。"
        "这里的 SNR/PSD 使用天空与偏振平均的有效灵敏度，不含逐源天线响应。",
        tone="info",
    )
    estimation_theory()

    if st.session_state.get("estimation_source_mode") not in {"default", "last_lens"}:
        st.session_state["estimation_source_mode"] = "default"
    source_mode = st.radio(
        "注入源",
        options=["default", "last_lens"],
        format_func=lambda value: (
            "独立模拟实验（默认 LISA 源，D_L=6608 Mpc）"
            if value == "default"
            else "使用上一步计算结果（03 透镜 → 04 分析）"
        ),
        horizontal=True,
        key="estimation_source_mode",
        on_change=invalidate_estimation_result,
    )
    pipeline_lensed = st.session_state.get(LENS_RESULT_KEY) if source_mode == "last_lens" else None
    if source_mode == "last_lens" and pipeline_lensed is None:
        callout(
            "尚无上一步透镜结果",
            "请先到 03 透镜模型模拟页计算透镜化波形，再回到本页使用“上一步计算结果”；"
            "或者切换到独立模拟实验。",
            tone="warn",
        )
        return
    pipeline_active = pipeline_lensed is not None
    pipeline_params = dict(pipeline_lensed.parameters) if pipeline_lensed is not None else {}
    if pipeline_active:
        st.session_state["estimation_lens_kind"] = pipeline_lensed.lens_name
        st.session_state["est_true_mass"] = float(pipeline_params.get("mass_lens_msun", 1.0e8))
        st.session_state["est_true_sigma"] = float(pipeline_params.get("sigma_v_kms", 20.0))
        st.session_state["est_pm_y"] = float(pipeline_params.get("source_position_y", 1.0))
        st.session_state["est_sis_y"] = float(pipeline_params.get("source_position_y", 0.5))
        analysis = st.session_state.get("analysis_last_snr")
        if analysis:
            st.session_state["est_detector"] = analysis.get("detector", "lisa")
            st.session_state["est_mode"] = analysis.get("mode", "plus")
            psd = analysis.get("psd_result")
            if st.session_state["est_detector"] == "custom" and psd is not None:
                for key, widget_key in {
                    "arm_length_m": "det_arm",
                    "acc_noise_level": "det_acc",
                    "oms_noise_level": "det_oms",
                }.items():
                    if key in psd.parameters:
                        st.session_state[widget_key] = float(psd.parameters[key])
        st.caption(
            "上一步模式继承：未透镜源波形、透镜模型与真值、透镜红移/SIS 距离、频率网格和"
            "分析页探测器/偏振配置；仍可修改搜索边界、噪声、频率抽样和算法预算。"
        )
    lens_kind = st.radio(
        "透镜模型",
        options=["point_mass", "sis"],
        format_func=lambda value: "点质量透镜" if value == "point_mass" else "SIS 透镜",
        horizontal=True,
        key="estimation_lens_kind",
        on_change=invalidate_estimation_result,
        disabled=pipeline_active,
    )

    with st.form("estimation_form", border=True):
        if lens_kind == "point_mass":
            cols = st.columns(4)
            true_scale = cols[0].number_input(
                "真实 M_L [M☉]", min_value=1e2, value=1.0e8, step=None, format="%.6g",
                key="est_true_mass", disabled=pipeline_active,
            )
            lower = cols[1].number_input(
                "M_L 下界 [M☉]", min_value=1e2, value=1.0e6, step=None, format="%.6g", key="est_mass_low"
            )
            upper = cols[2].number_input(
                "M_L 上界 [M☉]", min_value=1e2, value=1.0e10, step=None, format="%.6g", key="est_mass_high"
            )
            y_bounds_cols = cols[3].columns(2)
            y_low = y_bounds_cols[0].number_input("y 下界", min_value=1e-4, value=0.05, step=None, format="%.4g", key="est_y_low")
            y_high = y_bounds_cols[1].number_input("y 上界", min_value=1e-4, value=5.0, step=None, format="%.4g", key="est_y_high")
            true_y = cols[0].number_input(
                "真实 y", min_value=1e-4, value=1.0, step=None, format="%.4g",
                key="est_pm_y", disabled=pipeline_active,
            )
        else:
            cols = st.columns(4)
            true_scale = cols[0].number_input(
                "真实 σ_v [km/s]", min_value=1.0, value=20.0, step=None, format="%.6g",
                key="est_true_sigma", disabled=pipeline_active,
            )
            lower = cols[1].number_input(
                "σ_v 下界 [km/s]", min_value=1.0, value=10.0, step=None, format="%.6g", key="est_sigma_low"
            )
            upper = cols[2].number_input(
                "σ_v 上界 [km/s]", min_value=1.0, value=1000.0, step=None, format="%.6g", key="est_sigma_high"
            )
            y_bounds_cols = cols[3].columns(2)
            y_low = y_bounds_cols[0].number_input("y 下界", min_value=1e-4, value=0.05, step=None, format="%.4g", key="est_y_low_sis")
            y_high = y_bounds_cols[1].number_input("y 上界", min_value=1e-4, value=5.0, step=None, format="%.4g", key="est_y_high_sis")
            true_y = cols[0].number_input(
                "真实 y", min_value=1e-4, value=0.5, step=None, format="%.4g",
                key="est_sis_y", disabled=pipeline_active,
            )
            st.caption(
                "独立模式固定 z_L=0、D_L=1000 Mpc、D_S=2000 Mpc、D_LS=1000 Mpc；"
                "上一步模式继承透镜页的红移与距离。"
                "默认 σ_v=20 km/s 处于 LISA 波段波光学区；高 σ_v 会使双像延迟超过 T_FFT 并被限制。"
            )
            if float(true_y) >= 1.0:
                st.warning(
                    "SIS y≥1：几何光学下只有单像，2y t_E 不是实际双像时间延迟；"
                    "σ_v 可能无法恢复。搜索仍会执行，但结果需谨慎解释。"
                )

        cols = st.columns(4)
        detector_options = ["lisa", "taiji", "tianqin", "custom"]
        previous_detector = st.session_state.get("analysis_detector") or last_detector_choice()
        if previous_detector not in detector_options:
            previous_detector = last_detector_choice()
        detector = cols[0].selectbox(
            "探测器有效 PSD", options=detector_options,
            index=detector_options.index(previous_detector),
            format_func=lambda key: {
                "lisa": "LISA",
                "taiji": "太极 (Taiji)",
                "tianqin": "天琴 (TianQin)",
                "custom": "自定义探测器",
            }[key],
            key="est_detector",
        )
        noise = cols[1].checkbox("加入 PSD 彩色高斯噪声", value=True, key="est_noise")
        noise_seed = cols[2].number_input("噪声种子", min_value=0, value=1234, step=1, key="est_noise_seed")
        stride = cols[3].selectbox(
            "频率抽样步长",
            options=[1, 2, 4, 8, 16],
            index=0,
            format_func=lambda value: {
                1: "1 · 完整计算（默认）",
                2: "2 · 快速计算",
                4: "4 · 快速演示",
                8: "8 · 高速预览",
                16: "16 · 高速预览",
            }.get(value, str(value)),
            help=(
                "每个 N 个有效频点取一个并保留原 delta_f。"
                "减少频点会改变有效 SNR、似然和参数恢复结果，不能直接当作同一观测条件比较。"
            ),
            key="est_stride",
        )
        st.caption(
            "频率抽样默认 1；使用 2/4/8/16 会减少有效频点，从而改变 SNR、似然和参数恢复结果，"
            "这些结果不能直接当作同一观测条件下候选算法/参数的等价比较。"
        )
        custom_params = {}
        if detector == "custom":
            custom_params = custom_detector_parameters()
            st.caption(
                "自定义探测器的臂长、加速度噪声和光学读出噪声会同时写入 PSD 元数据、"
                "噪声生成、SNR 与参数估计实验记录。"
            )

        cols = st.columns(3)
        mode = cols[0].selectbox(
            "偏振模式", options=["plus", "both"],
            format_func=lambda value: "单偏振 h+" if value == "plus" else "双偏振功率和",
            key="est_mode",
        )
        algorithm = cols[1].selectbox(
            "算法",
            options=["PSO", "RT-PSO-BR", "PSO vs RT-PSO-BR", "Bilby + Dynesty"],
            key="est_algorithm",
        )

        with st.expander("算法预算", expanded=True):
            budget_cols = st.columns(3)
            particles = budget_cols[0].number_input("PSO 粒子数", min_value=4, value=32, step=4, key="est_particles")
            iterations = budget_cols[1].number_input("PSO 迭代数", min_value=5, value=80, step=5, key="est_iterations")
            pso_seed = budget_cols[2].number_input("PSO 随机种子", min_value=0, value=42, step=1, key="est_pso_seed")
            bilby_mode = st.selectbox(
                "Bilby 预算模式",
                options=["auto", "full", "custom"],
                index=0,
                format_func=lambda value: {
                    "auto": "自动 · 低预算（二维任务）",
                    "full": "完整 · 提高 nlive/减小 dlogz",
                    "custom": "自定义 nlive/dlogz",
                }[value],
                key="est_bilby_mode",
            )
            custom_bilby = bilby_mode == "custom"
            bilby_cols = st.columns(3)
            nlive = bilby_cols[0].number_input(
                "Bilby nlive", min_value=10, value=40, step=10, key="est_nlive", disabled=not custom_bilby
            )
            dlogz = bilby_cols[1].number_input(
                "Bilby dlogz", min_value=0.1, value=5.0, step=0.5, key="est_dlogz", disabled=not custom_bilby
            )
            bilby_seed = bilby_cols[2].number_input("Bilby 随机种子", min_value=0, value=77, step=1, key="est_bilby_seed")
            if bilby_mode == "auto":
                nlive_eff, dlogz_eff = 30, 5.0
            elif bilby_mode == "full":
                nlive_eff, dlogz_eff = 100, 1.0
            else:
                nlive_eff, dlogz_eff = int(nlive), float(dlogz)
            repeat_count = st.selectbox(
                "PSO 重复次数",
                options=[1, 5, 10, 20],
                index=0,
                key="est_pso_repeats",
                help="重复实验使用 pso_seed + index；每次运行独立初始化粒子，预算保持不变。",
            )
            st.caption(
                "Bilby+Dynesty 的真实采样时间随 SNR、nlive、dlogz 与频率步长变化；高 SNR、小 dlogz 会明显更慢。"
                "完整计算默认步长为 1；若用步长 4/8/16 做演示，请把它视为快速近似，不能与步长 1 的结果直接等价比较。"
            )

        submitted = st.form_submit_button("运行参数估计", type="primary", width="content")

    if submitted:
        st.session_state.pop(RESULT_KEY, None)
        st.session_state.pop(SAVED_KEY, None)
        try:
            source, source_label = _get_source(source_mode)
            scale_bounds = (float(lower), float(upper))
            y_bounds = (float(y_low), float(y_high))
            with st.spinner("正在构建注入数据、PSD 与似然..."):
                problem = build_lensing_problem(
                    lens_kind,
                    source,
                    true_mass_lens_msun=float(true_scale) if lens_kind == "point_mass" else 1.0e8,
                    true_sigma_v_kms=float(true_scale) if lens_kind == "sis" else 200.0,
                    true_y=float(true_y),
                    mass_bounds_msun=scale_bounds if lens_kind == "point_mass" else (1.0e6, 1.0e10),
                    sigma_bounds_kms=scale_bounds if lens_kind == "sis" else (100.0, 1000.0),
                    y_bounds=y_bounds,
                    true_z_lens=float(pipeline_params.get("z_lens", 0.0)),
                    true_d_l_mpc=float(pipeline_params.get("d_l_mpc", 1000.0)),
                    true_d_s_mpc=float(pipeline_params.get("d_s_mpc", 2000.0)),
                    true_d_ls_mpc=float(pipeline_params.get("d_ls_mpc", 1000.0)),
                    detector_key=detector,
                    detector_parameters=custom_params,
                    mode=mode,
                    noise=noise,
                    noise_seed=int(noise_seed),
                    frequency_stride=int(stride),
                )
            run_payload = {
                "algorithm": algorithm,
                "problem": problem,
                "problem_summary": problem.summary(),
                "true_vector": problem.true_vector.copy(),
                "budget": {
                    "pso_particles": int(particles),
                    "pso_iterations": int(iterations),
                    "pso_seed": int(pso_seed),
                    "pso_repeats": int(repeat_count),
                    "bilby_mode": bilby_mode,
                    "bilby_nlive": int(nlive_eff),
                    "bilby_dlogz": float(dlogz_eff),
                    "bilby_seed": int(bilby_seed),
                    "stride": int(stride),
                    "noise": bool(noise),
                    "noise_seed": int(noise_seed),
                    "detector_parameters": custom_params,
                },
            }
            if algorithm in {"PSO", "RT-PSO-BR", "PSO vs RT-PSO-BR"}:
                names = ["PSO", "RT-PSO-BR"] if algorithm == "PSO vs RT-PSO-BR" else [algorithm]
                pso_results = {}
                histories = {}
                repeat_records: dict[str, list[dict]] = {}
                with st.spinner(f"PSO/RT-PSO-BR 全局搜索及局部精修中（每算法 {repeat_count} 次）..."):
                    for name in names:
                        runs: list[dict] = []
                        first = None
                        for repeat_index in range(int(repeat_count)):
                            seed = int(pso_seed) + repeat_index
                            raw, refined, config = _run_pso_for_problem(
                                problem, name, int(particles), int(iterations), seed
                            )
                            if first is None:
                                first = (raw, refined, config)
                            runs.append(
                                {
                                    "algorithm": name,
                                    "repeat_index": repeat_index,
                                    "seed": seed,
                                    "raw_chi2": float(raw.best_objective),
                                    "refined_chi2": float(refined.objective),
                                    "raw_vector": raw.best_vector.tolist(),
                                    "refined_vector": refined.vector.tolist(),
                                    "evaluations": int(raw.evaluations),
                                    "elapsed_seconds": float(raw.elapsed_seconds),
                                    "refined_success": bool(refined.success),
                                    "topology": config.topology,
                                    "reflection": bool(config.reflection),
                                }
                            )
                        raw, refined, config = first
                        pso_results[name] = {
                            "raw": raw,
                            "refined": refined,
                            "config": config,
                        }
                        histories[name] = np.asarray(raw.history).tolist()
                        repeat_records[name] = runs
                run_payload["pso"] = {
                    name: {
                        "raw_best_vector": data["raw"].best_vector.tolist(),
                        "raw_chi2": data["raw"].best_objective,
                        "raw_evaluations": data["raw"].evaluations,
                        "raw_elapsed_seconds": data["raw"].elapsed_seconds,
                        "refined_vector": data["refined"].vector.tolist(),
                        "refined_chi2": data["refined"].objective,
                        "refined_success": data["refined"].success,
                        "refined_iterations": data["refined"].iterations,
                        "topology": data["config"].topology,
                        "reflection": data["config"].reflection,
                    }
                    for name, data in pso_results.items()
                }
                run_payload["pso_results"] = pso_results
                run_payload["pso_histories"] = histories
                run_payload["pso_repeats"] = repeat_records
            elif algorithm == "Bilby + Dynesty":
                with st.spinner("Bilby + Dynesty 嵌套采样中；高 SNR 或小 dlogz 可能需要数分钟..."):
                    bilby = run_bilby_dynesty(
                        problem, nlive=int(nlive_eff), dlogz=float(dlogz_eff), seed=int(bilby_seed)
                    )
                run_payload["bilby"] = bilby
                run_payload["bilby_samples"] = bilby.samples
                run_payload["bilby_meta"] = {
                    "median": bilby.median.tolist(),
                    "lower": bilby.lower.tolist(),
                    "upper": bilby.upper.tolist(),
                    "best_vector": bilby.best_vector.tolist(),
                    "log_evidence": bilby.log_evidence,
                    "log_evidence_err": bilby.log_evidence_err,
                    "log_noise_evidence": bilby.log_noise_evidence,
                    "log_bayes_factor": bilby.log_bayes_factor,
                    "n_samples": bilby.n_samples,
                    "elapsed_seconds": bilby.elapsed_seconds,
                    "nlive": bilby.nlive,
                    "dlogz": bilby.dlogz,
                    "seed": bilby.seed,
                }
            st.session_state[RESULT_KEY] = run_payload
        except Exception as exc:
            st.error(f"参数估计失败：{type(exc).__name__}: {exc}")

    payload = st.session_state.get(RESULT_KEY)
    if payload is None:
        callout(
            "等待参数估计",
            "选择注入源、透镜模型、探测器、算法和预算，然后运行真实的注入—恢复。"
            "没有计算时不会显示伪造的收敛曲线或后验图。",
            tone="info",
        )
        return

    problem = payload["problem"]
    section_header(
        "参数估计结果",
        f"算法：{payload['algorithm']} · {problem.psd_result.label} · {problem.frequency_stride}× 频率抽样",
    )
    _source_line(problem.source, "本次注入源")
    cards = st.columns(4)
    with cards[0]:
        stat_card("有效比较频点", str(problem.frequencies_hz.size), f"共 {problem.source.active_sample_count} 个有效频点")
    with cards[1]:
        stat_card("注入有效 SNR", f"{problem.true_snr():.4g}", "仅所选频点/偏振模式")
    with cards[2]:
        stat_card("注入噪声", "开启" if problem.noise_enabled else "关闭", f"seed={problem.noise_seed}")
    with cards[3]:
        stat_card("真值", f"y={problem.true_parameters.source_position_y:.4g}", "见下方恢复结果")

    if problem.lens_kind == "sis":
        _render_sis_timing(problem)

    if "pso_results" in payload:
        _render_pso(problem, payload["pso_results"])
    if payload.get("pso_repeats"):
        _render_pso_repeats(problem, payload["pso_repeats"])
    if "bilby" in payload:
        _render_bilby(problem, payload["bilby"])

    if st.button("保存估计结果到实验记录", key="estimation_save"):
        try:
            name = f"{payload['algorithm']} · {problem.lens_kind}"
            saved = _save_result(ctx, payload, name)
            st.session_state[SAVED_KEY] = saved
        except Exception as exc:
            st.error(f"保存失败：{type(exc).__name__}: {exc}")
    saved = st.session_state.get(SAVED_KEY)
    if saved:
        st.success(f"已保存到实验记录：{saved}")
