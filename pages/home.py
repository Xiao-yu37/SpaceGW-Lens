"""Page 01: project overview, workflow, environment and recent runs."""
from __future__ import annotations

import streamlit as st

from core.context import AppContext
from core.examples import run_point_mass_demo, run_sis_demo
from core.navigation import NAVIGATION
from core.report import build_session_report
from core.waveform.catalog import PROBE_DATE, status_counts, TESTED_LALSUITE_VERSION, TESTED_PYCBC_VERSION
from ui.components import flow_step, module_card, pill, safe, section_header, stat_card
from ui.session_state import (
    ANALYSIS_SNR_KEY,
    LENSING_RESULT_KEY,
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


def _package_rows(ctx: AppContext) -> list[dict[str, str]]:
    return [
        {
            "组件": pkg.key,
            "状态": "可用" if pkg.available else "缺失",
            "版本": pkg.version or "—",
            "必需": "是" if pkg.required else "否",
            "用途": pkg.role,
        }
        for pkg in ctx.environment.packages
    ]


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
    env = ctx.environment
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
            面向空间引力波探测的透镜化信号模拟、数据分析与参数估计平台。目标是把双黑洞波形、
            点质量与 SIS 波动光学、PSD 加权 SNR、PSO / RT-PSO-BR 以及 Bilby+Dynesty
            连接成一条可验证、可复现的科研计算流程。
          </p>
          <div class="sgw-hero-meta">
            {pill("v" + ctx.config.version + " · 阶段 2–7 已接入", "ok")}
            {pill("Python " + env.python_version, "info")}
            {pill("CPU 计算", "muted")}
            {pill("LISA · 太极 · 天琴", "muted")}
          </div>
        </div>
        """,
        unsafe_allow_html=True,
    )

    st.markdown(
        f"""
        <div class="sgw-callout">
          <div class="sgw-callout-title">当前阶段：第二轮核心功能已完成，正在做最终截图与交付验收</div>
          <div class="sgw-callout-body">
            八种波形模板、点质量/SIS 波动光学、PSD 加权 SNR、PSO / RT-PSO-BR / Bilby+Dynesty、
            LISA / 太极 / 天琴及自定义探测器、理论文献页、上一步工作流和三个示例预设均已接入真实计算。
            GitHub 已推送并通过 CI；最终截图、Docker 重建与验收记录仍在收尾。
          </div>
        </div>
        """,
        unsafe_allow_html=True,
    )

    st.markdown(
        """
        <div class="sgw-card" style="margin-bottom:.7rem;">
          <div class="sgw-kicker">One-click experiment</div>
          <p><strong>示例实验</strong>：点质量中等 SNR、SIS 波光学低延迟、PSO/RT 小预算预览。
          前两者真实运行到 LISA SNR 并跳转分析页；PSO 预览预填表单并跳转估计页。</p>
        </div>
        """,
        unsafe_allow_html=True,
    )
    demo_cols = st.columns(3)
    with demo_cols[0]:
        if st.button("开始一次完整模拟实验", type="primary", key="home_full_demo"):
            try:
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

    runs_total = len(ctx.run_store.list_runs())
    stats = st.columns(4)
    with stats[0]:
        stat_card("项目版本", f"v{ctx.config.version}", "第二轮 · 课程项目交付")
    with stats[1]:
        stat_card(
            "模板目录",
            "8",
            f"{counts['verified']} 个基础调用成功 · "
            f"{counts['verified_nonspinning']} 个零自旋成功 · "
            f"{counts['blocked_missing_data']} 个待 LAL 数据",
        )
    with stats[2]:
        if env.missing_required:
            stat_card("运行环境", f"缺少 {len(env.missing_required)} 项", "必需 Python 依赖")
        else:
            stat_card("运行环境", "依赖就绪", "PyCBC · LALSuite · Bilby · Dynesty")
    with stats[3]:
        stat_card("实验记录", str(runs_total), "本地 results/runs 清单")

    section_header("研究流程", "从探测器配置到可复现实验记录")
    flow = [
        ("选择探测器", "LISA、太极、天琴或自定义 PSD。"),
        ("设置源与模板", "质量、距离、倾角、自旋、频段与波形模板。"),
        ("生成未透镜化波形", "按模板真实参数接口生成频域/时域信号。"),
        ("应用引力透镜", "点质量或 SIS 模型给出复数 F(f)。"),
        ("时域与频域分析", "透镜前后对比、振幅、相位与时间延迟。"),
        ("PSD 加权 SNR", "同一单边 PSD、明确的积分上下限。"),
        ("参数估计", "PSO、RT-PSO-BR，以及独立的 Bilby+Dynesty。"),
        ("保存与复现", "配置、随机种子、环境快照、图表与结果。"),
    ]
    for row_start in range(0, len(flow), 4):
        columns = st.columns(4)
        for index, (title, body) in enumerate(flow[row_start : row_start + 4], start=row_start + 1):
            with columns[index - row_start - 1]:
                flow_step(index, title, body)

    section_header("七大模块", "统一导航、共享数据契约、独立计算服务")
    module_status = {
        "home": ("运行中", "ok", "项目概览、环境状态与实验记录。"),
        "waveform": (
            f"阶段 2 · {counts['verified'] + counts['verified_nonspinning']} 可生成 / {counts['blocked_missing_data']} 待数据",
            "ok" if counts["blocked_missing_data"] == 0 else "warn",
            "八种模板的生成、多模板比较、频域/时域/相位图、NPZ/JSON 与记录均已接入。",
        ),
        "lens": ("阶段 3–4 · 已接入", "ok", "点质量 Kummer 级数与 SIS Matsunaga-Yamamoto 级数的波光学 F(f)，含数值诊断与几何极限。"),
        "analysis": ("阶段 5 · 已接入", "ok", "PSD 加权 SNR、累计 SNR、参数扫描和透镜前后对比。"),
        "estimation": ("阶段 6 · 已接入", "ok", "PSO / RT-PSO-BR 二维透镜参数搜索与局部精修，以及 Bilby+Dynesty 后验采样。"),
        "detector": ("阶段 7 · 已接入", "ok", "LISA SciRD、太极和天琴解析有效 PSD，以及自定义 LISA-like 噪声参数。"),
        "theory": ("参考", "info", "理论公式、文献来源和实际代码模块的对照。"),
    }
    for row_start in range(0, len(NAVIGATION), 3):
        columns = st.columns(3)
        for index, item in enumerate(NAVIGATION[row_start : row_start + 3], start=row_start):
            status_text, tone, description = module_status[item.key]
            with columns[index - row_start]:
                st.markdown(
                    module_card(
                        item,
                        status_text=status_text,
                        tone=tone,
                        description=description,
                    ),
                    unsafe_allow_html=True,
                )

    section_header("运行环境", "检查记录来自当前解释器与已安装包")
    package_names = ["pycbc", "lalsuite", "bilby", "dynesty", "streamlit", "plotly"]
    package_map = {pkg.key: pkg for pkg in env.packages}
    badges = "".join(
        pill(
            f"{name} {package_map[name].version}" if package_map[name].available else f"{name} 缺失",
            "ok" if package_map[name].available else "blocked",
        )
        for name in package_names
    )
    st.markdown(
        f"""
        <div class="sgw-card">
          <div class="sgw-kicker" style="margin-bottom:.55rem;">Runtime snapshot</div>
          <div style="display:flex;flex-wrap:wrap;gap:.45rem;margin-bottom:.75rem;">{badges}</div>
          <p>
            Python {safe(env.python_version)} · {safe(env.platform_system)} {safe(env.platform_release)}
            · {safe(env.cpu_count or "?")} 个逻辑 CPU。
            {safe('Git 提交：' + env.git_commit if env.git_commit else '当前 Git 仓库尚无提交或未初始化。')}
          </p>
        </div>
        """,
        unsafe_allow_html=True,
    )
    if env.missing_required:
        st.warning("缺少必需依赖：" + "、".join(env.missing_required))
    with st.expander("查看完整环境快照", expanded=False):
        st.caption(f"采集时间（UTC）：{env.captured_at_utc}")
        st.dataframe(_package_rows(ctx), hide_index=True)
        st.markdown(
            f'<div class="sgw-note">模板快速检查：PyCBC {safe(TESTED_PYCBC_VERSION)} / '
            f'LALSuite {safe(TESTED_LALSUITE_VERSION)}，检查日期 {safe(PROBE_DATE)}。'
            "检查只确认调用兼容性，不代表模板在任意质量、自旋或空间探测器波段都适用。</div>",
            unsafe_allow_html=True,
        )

    section_header("实验报告", "从当前会话的真实结果生成 Markdown 并保存")
    report_run_id = st.session_state.get("home_report_run_id")
    if st.button("生成当前实验报告", key="generate_session_report"):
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

    section_header("实验记录", "每个运行目录包含 manifest.json 与 artifacts/")
    if st.button("保存当前环境体检记录", key="save_environment_snapshot"):
        _save_environment_snapshot(ctx)
        st.rerun()

    runs = ctx.run_store.list_runs(limit=8)
    if runs:
        st.dataframe(_run_rows(ctx, limit=8), hide_index=True)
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
