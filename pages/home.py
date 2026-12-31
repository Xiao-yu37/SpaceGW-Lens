"""Page 01: project overview, workflow, environment and recent runs."""
from __future__ import annotations

import streamlit as st

from core.context import AppContext
from core.report import build_session_report
from core.waveform.catalog import status_counts
from ui.components import safe, section_header, stat_card
from ui.session_state import (
    ANALYSIS_SNR_KEY,
    LENSING_RESULT_KEY,
    WAVEFORM_BAND_POLICY_KEY,
    WAVEFORM_BAND_POLICY_VERSION,
    WAVEFORM_RESULT_KEY,
    invalidate_after_waveform,
    invalidate_estimation_result,
)

FLASH_KEY = "spacegw_home_flash"


def _utc_label(value: str) -> str:
    return value.replace("T", " ").replace("+00:00", " UTC")


def _save_environment_snapshot(ctx: AppContext) -> None:
    run = None
    try:
        run = ctx.run_store.create(
            module="environment-check",
            name="运行环境体检",
            description="保存当前 Python 依赖、平台与 Git 状态的快照。",
            config={
                "phase": 1,
                "python_version": ctx.environment.python_version,
                "required_packages_ready": ctx.environment.ready,
            },
            tags=("phase1", "environment"),
        )
        ctx.run_store.set_status(run.run_id, "running")
        ctx.run_store.save_json_artifact(
            run.run_id,
            "environment.json",
            ctx.environment.to_dict(),
            kind="json",
            description="运行环境快照",
        )
        ctx.run_store.set_status(run.run_id, "completed")
        st.session_state[FLASH_KEY] = (
            "success",
            f"环境体检记录已保存：{run.run_id}",
        )
    except Exception as exc:  # show a clear UI error without hiding the source
        if run is not None:
            try:
                ctx.run_store.set_status(run.run_id, "failed", error=str(exc))
            except Exception:
                pass
        st.session_state[FLASH_KEY] = (
            "error",
            f"保存环境体检记录失败：{type(exc).__name__}: {exc}",
        )


def _activate_demo(demo: dict) -> None:
    invalidate_after_waveform()
    st.session_state[WAVEFORM_RESULT_KEY] = demo["source"]
    st.session_state[WAVEFORM_BAND_POLICY_KEY] = WAVEFORM_BAND_POLICY_VERSION
    st.session_state[LENSING_RESULT_KEY] = demo["lensed"]
    st.session_state[ANALYSIS_SNR_KEY] = {
        "detector": "lisa",
        "mode": "plus",
        "psd_result": demo["psd_result"],
        "lensed": demo["lensed_snr"],
        "unlensed": demo["unlensed_snr"],
    }
    st.session_state["analysis_detector"] = "lisa"
    st.session_state["analysis_mode"] = "plus"
    st.session_state.pop("waveform_saved_run_id", None)
    st.session_state.pop("waveform_last_comparison", None)


def _run_rows(ctx: AppContext, limit: int) -> list[dict[str, str]]:
    return [
        {
            "运行 ID": run.run_id,
            "模块": run.module,
            "名称": run.name,
            "状态": run.status,
            "创建时间（UTC）": _utc_label(run.created_at),
        }
        for run in ctx.run_store.list_runs(limit=limit)
    ]


def render(ctx: AppContext) -> None:
    counts = status_counts()

    flash = st.session_state.pop(FLASH_KEY, None)
    if flash:
        kind, message = flash
        getattr(st, kind)(message)

    st.markdown(
        f"""
        <div class="sgw-hero">
          <div class="sgw-hero-kicker">Space-based gravitational-wave lensing workbench</div>
          <h1>SpaceGW-Lens</h1>
          <p class="sgw-lead">
            面向空间引力波探测的透镜化信号模拟、数据分析与参数估计平台。
            把真实波形、波光学透镜、PSD 加权 SNR 和参数估计连成一条可复现的计算流程。
          </p>
        </div>
        """,
        unsafe_allow_html=True,
    )

    section_header("快速开始", "点质量示例、SIS 波光学示例或 PSO/RT 快速预览")
    demo_cols = st.columns(3)
    with demo_cols[0]:
        if st.button("开始一次透镜化模拟示例", type="primary", key="home_full_demo"):
            try:
                from core.examples import run_point_mass_demo

                with st.spinner("正在运行波形 → 点质量透镜 → LISA SNR 示例..."):
                    demo = run_point_mass_demo()
                _activate_demo(demo)
                st.query_params["page"] = "analysis"
                st.rerun()
            except Exception as exc:
                st.error(f"一键示例失败：{type(exc).__name__}: {exc}")
    with demo_cols[1]:
        if st.button("SIS 波光学示例", key="home_sis_demo"):
            try:
                from core.examples import run_sis_demo

                with st.spinner("正在运行波形 → SIS 波光学透镜 → LISA SNR 示例..."):
                    demo = run_sis_demo()
                _activate_demo(demo)
                st.query_params["page"] = "analysis"
                st.rerun()
            except Exception as exc:
                st.error(f"SIS 示例失败：{type(exc).__name__}: {exc}")
    with demo_cols[2]:
        if st.button("高速 PSO 预览", key="home_pso_preview"):
            invalidate_estimation_result()
            st.session_state["estimation_source_mode"] = "default"
            st.session_state["estimation_lens_kind"] = "point_mass"
            st.session_state["est_algorithm"] = "PSO vs RT-PSO-BR"
            st.session_state["est_particles"] = 8
            st.session_state["est_iterations"] = 10
            st.session_state["est_stride"] = 8
            st.session_state["est_noise"] = False
            st.session_state["est_pso_repeats"] = 1
            st.query_params["page"] = "estimation"
            st.rerun()

    st.caption(
        "首页的一键示例使用 IMRPhenomD、3e4+3e4 M☉、0.4–2.2 mHz 的低频旋近段；"
        "它不包含该源的并合与铃宕。要看完整 IMR 波形，请到波形页使用 1e6+1e6 M☉、0.4–8.8 mHz，"
        "并检查模板适用范围。"
    )

    runs_total = len(ctx.run_store.list_runs())
    stats = st.columns(4)
    with stats[0]:
        stat_card(
            "波形模板",
            "8",
            f"{counts['verified']} 个基础调用成功 · {counts['blocked_missing_data']} 个待 LAL 数据",
        )
    with stats[1]:
        stat_card("功能模块", "7", "波形 · 透镜 · 分析 · 估计 · 探测器 · 理论")
    with stats[2]:
        stat_card("自动化测试", "119", "真实计算、API、解析基准与页面回归")
    with stats[3]:
        stat_card("实验记录", str(runs_total), "本地 results/runs 清单")

    section_header("实验记录", "生成报告，或保存一次真实环境检查")
    report_run_id = st.session_state.get("home_report_run_id")
    action_cols = st.columns(2)
    with action_cols[0]:
        report_clicked = st.button("生成当前实验报告", key="generate_session_report")
    with action_cols[1]:
        environment_clicked = st.button("保存当前环境体检记录", key="save_environment_snapshot")
    if report_clicked:
        report_run = None
        try:
            report = build_session_report(ctx, st.session_state)
            report_run = ctx.run_store.create(
                module="session-report",
                name="当前会话实验报告",
                description="根据当前浏览器会话中最后一次有效计算结果生成的 Markdown 报告。",
                config={
                    "generated_at_utc": report.splitlines()[2] if len(report.splitlines()) > 2 else "",
                    "scope": "current_session",
                },
                tags=("report", "session"),
            )
            ctx.run_store.set_status(report_run.run_id, "running")
            ctx.run_store.save_bytes_artifact(
                report_run.run_id,
                "report.md",
                report.encode("utf-8"),
                kind="markdown",
                description="当前会话实验报告",
            )
            ctx.run_store.set_status(report_run.run_id, "completed")
            st.session_state["home_report_markdown"] = report
            st.session_state["home_report_run_id"] = report_run.run_id
            st.session_state[FLASH_KEY] = ("success", f"实验报告已保存：{report_run.run_id}")
            st.rerun()
        except Exception as exc:
            if report_run is not None:
                try:
                    ctx.run_store.set_status(report_run.run_id, "failed", error=str(exc))
                except Exception:
                    pass
            st.error(f"生成实验报告失败：{type(exc).__name__}: {exc}")
    report_markdown = st.session_state.get("home_report_markdown")
    if report_run_id:
        st.caption(f"最近报告运行：{report_run_id}（results/runs/.../artifacts/report.md）")
    if report_markdown:
        st.download_button(
            "下载实验报告 Markdown",
            data=report_markdown,
            file_name="spacegw_lens_report.md",
            mime="text/markdown",
            key="download_session_report",
        )

    if environment_clicked:
        _save_environment_snapshot(ctx)
        st.rerun()

    runs = ctx.run_store.list_runs(limit=5)
    if runs:
        st.dataframe(_run_rows(ctx, limit=5), hide_index=True)
        if runs_total > len(runs):
            st.caption(f"共 {runs_total} 条记录，显示最近 {len(runs)} 条。")
    else:
        st.markdown(
            """
            <div class="sgw-callout">
              <div class="sgw-callout-title">尚无实验记录</div>
              <div class="sgw-callout-body">
                点击“保存当前环境体检记录”会创建一个真实运行目录和产物，用于验证实验管理链路。
              </div>
            </div>
            """,
            unsafe_allow_html=True,
        )

    st.markdown(
        f'<div class="sgw-note" style="margin-top:1.25rem;">'
        f"{safe(ctx.config.project_name)} · 七页面科研计算框架 · 所有数值结果必须来自已运行的模块。</div>",
        unsafe_allow_html=True,
    )
