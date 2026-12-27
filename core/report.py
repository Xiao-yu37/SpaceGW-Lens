"""Generate a factual Markdown report from the current session results."""
from __future__ import annotations

import json
from datetime import datetime, timezone
from typing import Any

from core.context import AppContext


def _value(value: Any) -> str:
    if isinstance(value, float):
        return f"{value:.6g}"
    return str(value)


def _json_block(title: str, data: Any) -> list[str]:
    return [
        f"### {title}",
        "",
        "```json",
        json.dumps(data, ensure_ascii=False, indent=2, default=str),
        "```",
        "",
    ]


def build_session_report(ctx: AppContext, state: Any) -> str:
    """Build a Markdown report from objects in the current Streamlit session.

    The report never invents values: sections without a stored result are
    marked "未运行".  It includes the exact PSD/noise/frequency-sampling caveats
    needed to interpret the displayed SNR and inference results.
    """
    generated = datetime.now(timezone.utc).isoformat(timespec="seconds")
    lines = [
        "# SpaceGW-Lens 实验报告",
        "",
        f"- 生成时间（UTC）：{generated}",
        f"- 项目版本：{ctx.config.version}",
        f"- Python：{ctx.environment.python_version}",
        f"- Git 提交：{ctx.environment.git_commit or '未知'}",
        f"- 报告范围：当前浏览器会话中最后一次有效计算",
        "",
        "> 本报告仅汇总真实运行结果；未运行的模块标记为“未运行”。"
        "SNR 使用天空/偏振平均有效 PSD，不包含逐源天线响应或完整 TDI 波形。",
        "",
    ]

    waveform = state.get("waveform_last_result")
    if waveform is None:
        lines += ["## 1. 未透镜化波形", "", "未运行。", ""]
    else:
        summary = waveform.summary()
        params = waveform.parameters
        lines += [
            "## 1. 未透镜化波形",
            "",
            f"- 模板：{waveform.template}（{waveform.category}，native {waveform.native_domain}）",
            f"- m1={params.mass1_msun:.6g} M☉, m2={params.mass2_msun:.6g} M☉, "
            f"D_L={params.distance_mpc:.6g} Mpc, iota={params.inclination_rad:.6g} rad",
            f"- f_lower={summary['f_lower_hz']:.6g} Hz, f_active_max={summary['f_active_max_hz']:.6g} Hz, "
            f"f_Nyquist={summary['f_nyquist_hz']:.6g} Hz",
            f"- Δf={summary['delta_f_hz']:.6g} Hz, Δt={summary['delta_t_s']:.6g} s, "
            f"FFT 时长={summary['duration_s']:.6g} s",
            f"- 有效频点数：{summary['n_freq_band']}；生成耗时：{summary['generation_seconds']:.3f} s",
            "",
        ]

    lensed = state.get("lensing_last_result")
    if lensed is None:
        lines += ["## 2. 引力透镜", "", "未运行。", ""]
    else:
        lines += [
            "## 2. 引力透镜",
            "",
            f"- 模型：{lensed.lens_name}",
            f"- 参数：`{json.dumps(dict(lensed.parameters), ensure_ascii=False, default=str)}`",
            "",
            "镜头诊断与分支信息：",
            "",
        ]
        lines += _json_block("lens diagnostics", lensed.diagnostics)
        if lensed.lens_name == "sis":
            timing = {
                key: lensed.diagnostics.get(key)
                for key in (
                    "sis_two_images",
                    "sis_fft_duration_seconds",
                    "sis_time_delay_seconds",
                    "sis_fringe_spacing_hz",
                    "sis_alias_risk",
                    "sis_fringe_resolved",
                )
            }
            lines += _json_block("SIS timing", timing)

    analysis = state.get("analysis_last_snr")
    if analysis is None:
        lines += ["## 3. 透镜化信号分析", "", "未运行。", ""]
    else:
        psd = analysis.get("psd_result")
        lensed_snr = analysis.get("lensed")
        unlensed_snr = analysis.get("unlensed")
        lines += [
            "## 3. 透镜化信号分析",
            "",
            f"- 探测器：{analysis.get('detector')} / {getattr(psd, 'label', '')}",
            f"- 偏振模式：{analysis.get('mode')}",
            f"- 透镜化 SNR：{lensed_snr.snr:.6g}（{lensed_snr.frequency_count} 个频点）",
            f"- 未透镜化 SNR：{unlensed_snr.snr:.6g}",
            f"- SNR 比值：{lensed_snr.snr / max(unlensed_snr.snr, 1e-300):.6g}",
            "",
        ]
        if psd is not None:
            lines += _json_block("PSD metadata", psd.parameters)
        lines += [
            "SNR 公式：$\\rho^2=4\\Delta f\\sum |h(f)|^2/S_n(f)$（单边有效 PSD）。",
            "",
        ]

    estimation = state.get("estimation_last_result")
    if estimation is None:
        lines += ["## 4. 参数估计", "", "未运行。", ""]
    else:
        lines += [
            "## 4. 参数估计",
            "",
            f"- 算法：{estimation.get('algorithm')}",
            f"- 预算：`{json.dumps(estimation.get('budget', {}), ensure_ascii=False, default=str)}`",
            "",
        ]
        lines += _json_block("problem summary", estimation.get("problem_summary", {}))
        if "pso" in estimation:
            lines += _json_block("PSO / RT-PSO-BR", estimation["pso"])
        if "bilby" in estimation:
            bilby = estimation["bilby"]
            lines += _json_block(
                "Bilby / Dynesty",
                {
                    "n_samples": getattr(bilby, "n_samples", None),
                    "nlive": getattr(bilby, "nlive", None),
                    "dlogz": getattr(bilby, "dlogz", None),
                    "seed": getattr(bilby, "seed", None),
                    "termination": getattr(bilby, "termination_reason", None),
                    "log_evidence": getattr(bilby, "log_evidence", None),
                },
            )
        lines += [
            "当前估计只搜索透镜参数；源参数、透镜红移和 SIS 距离固定。"
            "低 PSO 预算或低 nlive 不能当作充分收敛证明。",
            "",
        ]

    lines += [
        "## 5. 复现与适用范围",
        "",
        "- 页面参数、随机种子、频率网格、探测器参数和预算见上；"
        "已保存运行记录可在 `results/runs/` 查看 manifest 与 artifact。",
        "- 若修改源、透镜、探测器或频率抽样，旧的下游结果会被清除；"
        "本报告只代表生成时的会话状态。",
        "- 物理模型边界：波形模板与 LALSuite 数据版本有关；"
        "透镜计算为点质量/SIS 波光学；噪声为单边 PSD 高斯频域噪声；"
        "参数估计为当前固定源二维搜索。",
        "",
    ]
    return "\n".join(lines)
