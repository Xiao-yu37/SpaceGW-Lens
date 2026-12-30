"""Real scientific computations exposed to the WeChat Mini Program.

Every number returned here is computed from the same ``core`` functions used by
the Streamlit workbench.  Nothing is a browser-side mock.  The API only adds
JSON serialization, limits and base64 PNG rendering for the mobile client.
"""
from __future__ import annotations

import base64
import io
import math
import time
from typing import Any

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np

from core.analysis import snr_for_detector
from core.detector import DETECTOR_BY_KEY, DETECTOR_KEYS
from core.estimation import PSOConfig, build_lensing_problem, run_pso
from core.lens import (
    PointMassLens,
    PointMassLensParameters,
    SISLens,
    SISLensParameters,
)
from core.waveform import (
    BinaryParameters,
    WaveformGrid,
    WaveformRequest,
    f_isco_hz,
    generate_waveform,
)
from core.waveform.catalog import TEMPLATES_BY_NAME, status_counts
from core.waveform.derived import derived_quantities

from .plots import (
    lens_png,
    pso_png,
    snr_png,
    waveform_png,
)

DEFAULT_SOURCE: dict[str, Any] = {
    "template": "IMRPhenomD",
    "mass1": 1.0e6,
    "mass2": 1.0e6,
    "distance": 6608.0,
    "inclination_deg": 60.0,
    "f_lower": 4.0e-4,
    "f_final": 8.8e-3,
    "delta_f": 1.0 / 2.0**18,
    "full_imr": True,
}

DEFAULT_LENS: dict[str, Any] = {
    "kind": "point_mass",
    "mass_lens_msun": 1.0e8,
    "source_position_y": 1.0,
    "z_lens": 0.0,
    "sigma_v_kms": 20.0,
    "d_l_mpc": 1000.0,
    "d_s_mpc": 2000.0,
    "d_ls_mpc": 1000.0,
}

DEFAULT_PSO = {
    "particles": 8,
    "iterations": 10,
    "frequency_stride": 8,
    "noise": False,
    "seed": 1234,
    "refine": False,
}


def _number(payload: dict[str, Any], key: str, default: float) -> float:
    raw = payload.get(key, default)
    try:
        value = float(raw)
    except (TypeError, ValueError) as exc:
        raise ValueError(f"{key} must be a finite number") from exc
    if not math.isfinite(value):
        raise ValueError(f"{key} must be finite")
    return value


def _positive(payload: dict[str, Any], key: str, default: float) -> float:
    value = _number(payload, key, default)
    if value <= 0.0:
        raise ValueError(f"{key} must be positive")
    return value


def source_spec(payload: dict[str, Any]) -> dict[str, Any]:
    """Merge a Mini Program source payload with safe defaults."""
    source = dict(DEFAULT_SOURCE)
    source.update(payload or {})
    template = str(source.get("template", DEFAULT_SOURCE["template"]))
    if template not in TEMPLATES_BY_NAME:
        raise ValueError(f"unknown waveform template: {template}")
    return {
        "template": template,
        "mass1": _positive(source, "mass1", DEFAULT_SOURCE["mass1"]),
        "mass2": _positive(source, "mass2", DEFAULT_SOURCE["mass2"]),
        "distance": _positive(source, "distance", DEFAULT_SOURCE["distance"]),
        "inclination_deg": _number(
            source, "inclination_deg", DEFAULT_SOURCE["inclination_deg"]
        ),
        "f_lower": _positive(source, "f_lower", DEFAULT_SOURCE["f_lower"]),
        "f_final": _positive(source, "f_final", DEFAULT_SOURCE["f_final"]),
        "delta_f": _positive(source, "delta_f", DEFAULT_SOURCE["delta_f"]),
        "full_imr": bool(source.get("full_imr", True)),
    }


def lens_spec(payload: dict[str, Any]) -> dict[str, Any]:
    """Merge a Mini Program lens payload with safe defaults."""
    payload = payload or {}
    lens = dict(DEFAULT_LENS)
    lens.update(payload)
    kind = str(lens.get("kind", "point_mass"))
    if kind not in {"point_mass", "sis"}:
        raise ValueError("lens kind must be 'point_mass' or 'sis'")
    spec: dict[str, Any] = {
        "kind": kind,
        "source_position_y": _positive(
            lens, "source_position_y", DEFAULT_LENS["source_position_y"]
        ),
        "z_lens": _number(lens, "z_lens", DEFAULT_LENS["z_lens"]),
    }
    if spec["z_lens"] < 0.0:
        raise ValueError("z_lens must be non-negative")
    if kind == "point_mass":
        spec["mass_lens_msun"] = _positive(
            lens, "mass_lens_msun", DEFAULT_LENS["mass_lens_msun"]
        )
    else:
        spec["sigma_v_kms"] = _positive(
            lens, "sigma_v_kms", DEFAULT_LENS["sigma_v_kms"]
        )
        for key in ("d_l_mpc", "d_s_mpc", "d_ls_mpc"):
            spec[key] = _positive(lens, key, DEFAULT_LENS[key])
        if spec["d_ls_mpc"] > spec["d_s_mpc"]:
            raise ValueError("D_LS must not exceed D_S")
    return spec


def detector_spec(payload: dict[str, Any]) -> tuple[str, str]:
    key = str((payload or {}).get("detector", "lisa"))
    if key not in DETECTOR_KEYS:
        raise ValueError(f"unknown detector: {key}")
    mode = str((payload or {}).get("mode", "plus"))
    if mode not in {"plus", "both"}:
        raise ValueError("mode must be 'plus' or 'both'")
    return key, mode


def generate_source(source: dict[str, Any]):
    """Generate the real unlensed source with the workbench's full-band policy."""
    template = TEMPLATES_BY_NAME[source["template"]]
    total_mass = source["mass1"] + source["mass2"]
    f_final = source["f_final"]
    full_imr_applied = False
    if template.category in {"IMR", "EOB"} and source.get("full_imr", True):
        lower_full = 4.0 * f_isco_hz(total_mass)
        if f_final < lower_full:
            f_final = lower_full
            full_imr_applied = True
    grid = WaveformGrid(
        f_lower_hz=source["f_lower"],
        f_final_hz=f_final,
        delta_f_hz=source["delta_f"],
        nyquist_factor=2,
    )
    params = BinaryParameters(
        mass1_msun=source["mass1"],
        mass2_msun=source["mass2"],
        distance_mpc=source["distance"],
        inclination_rad=math.radians(source["inclination_deg"]),
    )
    request = WaveformRequest(
        template=source["template"],
        parameters=params,
        grid=grid,
        allow_adaptive_sampling=True,
        max_nyquist_factor=16,
    )
    result = generate_waveform(request)
    result.metadata["api_full_imr_applied"] = bool(full_imr_applied)
    return result


def _summary(result) -> dict[str, Any]:
    derived = derived_quantities(result)
    summary = result.summary()
    summary.update(
        {
            "f_isco_hz": float(derived["f_isco_hz"]),
            "phase_cycles": (
                float(derived["phase_cycles_in_band"])
                if derived["phase_cycles_in_band"] is not None
                else None
            ),
            "stage_hint": derived["stage_hint"],
            "source_frame_note": derived["source_frame_note"],
            "full_imr_applied": bool(result.metadata.get("api_full_imr_applied", False)),
            "requested_f_final_hz": float(result.requested_grid.f_final_hz),
        }
    )
    return summary


def _lens_and_source(payload: dict[str, Any]):
    source = generate_source(source_spec((payload or {}).get("source") or payload))
    lens = lens_spec((payload or {}).get("lens") or payload)
    if lens["kind"] == "point_mass":
        model = PointMassLens()
        parameters = PointMassLensParameters(
            mass_lens_msun=lens["mass_lens_msun"],
            source_position_y=lens["source_position_y"],
            z_lens=lens["z_lens"],
        )
    else:
        model = SISLens()
        parameters = SISLensParameters(
            sigma_v_kms=lens["sigma_v_kms"],
            source_position_y=lens["source_position_y"],
            z_lens=lens["z_lens"],
            d_l_mpc=lens["d_l_mpc"],
            d_s_mpc=lens["d_s_mpc"],
            d_ls_mpc=lens["d_ls_mpc"],
        )
    lensed = model.apply(source, parameters)
    return source, lensed, lens, model, parameters


def compute_overview() -> dict[str, Any]:
    counts = status_counts()
    detectors = [
        {
            "key": spec.key,
            "label": spec.label,
            "short": spec.short,
            "description": spec.description,
        }
        for spec in DETECTOR_BY_KEY.values()
    ]
    return {
        "ok": True,
        "project": "SpaceGW-Lens",
        "version": "0.7.0",
        "templates": 8,
        "pages": 7,
        "tests": 117,
        "detectors": detectors,
        "verified_templates": counts["verified"],
        "verified_nonspinning": counts["verified_nonspinning"],
        "blocked_missing_data": counts["blocked_missing_data"],
        "api_note": (
            "All results are computed by the Python core. No waveform, SNR or "
            "posterior is mocked in the Mini Program."
        ),
    }


def compute_waveform(payload: dict[str, Any]) -> dict[str, Any]:
    source = generate_source(source_spec(payload))
    summary = _summary(source)
    return {
        "ok": True,
        "mode": "waveform",
        "summary": summary,
        "image": waveform_png(source),
        "disclaimer": (
            "真实 PyCBC/LALSuite 波形；IMR/EOB 默认延伸到并合/铃宕。"
            "图片仅供移动端预览，完整数值以 NPZ/JSON 为准。"
        ),
    }


def compute_lens(payload: dict[str, Any]) -> dict[str, Any]:
    source, lensed, lens, model, parameters = _lens_and_source(payload)
    detector_key, mode = detector_spec(payload)
    snr = snr_for_detector(lensed, detector_key, mode=mode, tdi="sky-averaged")
    unlensed_snr = snr_for_detector(source, detector_key, mode=mode, tdi="sky-averaged")
    response = lensed.amplification
    return {
        "ok": True,
        "mode": "lens",
        "lens": {
            "kind": lens["kind"],
            "label": model.label,
            "parameters": parameters.as_dict(),
            "method_counts": response.diagnostics.get("method_counts", {}),
            "max_absolute_amplification": float(np.max(np.abs(response.amplification))),
            "min_absolute_amplification": float(np.min(np.abs(response.amplification))),
            "source": source.summary(),
        },
        "snr": {
            "lensed": float(snr.snr),
            "unlensed": float(unlensed_snr.snr),
            "ratio": float(snr.snr / unlensed_snr.snr) if unlensed_snr.snr > 0 else None,
            "detector": snr.detector,
            "mode": snr.mode,
            "convention": snr.convention,
        },
        "image": lens_png(lensed, response),
        "disclaimer": (
            "点质量 Eq. (17) 或 SIS 波动光学；SNR 是天空/偏振平均有效 PSD "
            "加权，不含逐源天线响应或完整 TDI 波形。"
        ),
    }


def compute_snr(payload: dict[str, Any]) -> dict[str, Any]:
    source, lensed, lens, model, _parameters = _lens_and_source(payload)
    detector_key, mode = detector_spec(payload)
    lensed_snr = snr_for_detector(lensed, detector_key, mode=mode, tdi="sky-averaged")
    unlensed_snr = snr_for_detector(source, detector_key, mode=mode, tdi="sky-averaged")
    return {
        "ok": True,
        "mode": "snr",
        "detector": DETECTOR_BY_KEY[detector_key].label,
        "frequency_count": int(lensed.active_band()[0].size),
        "lensed": float(lensed_snr.snr),
        "unlensed": float(unlensed_snr.snr),
        "ratio": float(lensed_snr.snr / unlensed_snr.snr) if unlensed_snr.snr > 0 else None,
        "mode_label": mode,
        "convention": lensed_snr.convention,
        "lens_label": model.label,
        "image": snr_png(lensed, detector_key, mode),
        "disclaimer": (
            "4·Σ(|h|²/S_n)·Δf，单侧有效 PSD；这是源端单通道 SNR，"
            "不是完整 LISA/TDI 探测链 SNR。"
        ),
    }


def compute_estimate(payload: dict[str, Any]) -> dict[str, Any]:
    source, lensed, lens, model, parameters = _lens_and_source(payload)
    detector_key, mode = detector_spec(payload)
    pso = dict(DEFAULT_PSO)
    input_pso = (payload or {}).get("pso") or {}
    pso.update(input_pso)
    particles = int(pso.get("particles", DEFAULT_PSO["particles"]))
    iterations = int(pso.get("iterations", DEFAULT_PSO["iterations"]))
    stride = int(pso.get("frequency_stride", DEFAULT_PSO["frequency_stride"]))
    seed = int(pso.get("seed", DEFAULT_PSO["seed"]))
    noise = bool(pso.get("noise", DEFAULT_PSO["noise"]))
    refine = bool(pso.get("refine", DEFAULT_PSO["refine"]))
    if not 2 <= particles <= 64:
        raise ValueError("particles must be between 2 and 64")
    if not 1 <= iterations <= 200:
        raise ValueError("iterations must be between 1 and 200")
    if not 1 <= stride <= 32:
        raise ValueError("frequency_stride must be between 1 and 32")
    if lens["kind"] == "point_mass":
        problem = build_lensing_problem(
            "point_mass",
            source,
            true_mass_lens_msun=lens["mass_lens_msun"],
            true_y=lens["source_position_y"],
            true_z_lens=lens["z_lens"],
            detector_key=detector_key,
            mode=mode,
            noise=noise,
            noise_seed=seed,
            frequency_stride=stride,
        )
    else:
        problem = build_lensing_problem(
            "sis",
            source,
            true_sigma_v_kms=lens["sigma_v_kms"],
            true_y=lens["source_position_y"],
            true_z_lens=lens["z_lens"],
            true_d_l_mpc=lens["d_l_mpc"],
            true_d_s_mpc=lens["d_s_mpc"],
            true_d_ls_mpc=lens["d_ls_mpc"],
            detector_key=detector_key,
            mode=mode,
            noise=noise,
            noise_seed=seed,
            frequency_stride=stride,
        )
    started = time.perf_counter()
    config = PSOConfig(
        particles=particles,
        iterations=iterations,
        seed=seed,
    )
    result = run_pso(problem.chi2, problem.bounds, config=config)
    refined = None
    if refine:
        from core.estimation import refine_local

        refined_result = refine_local(problem.chi2, result.best_vector, problem.bounds)
        refined = {
            "vector": [float(value) for value in refined_result.vector],
            "objective": float(refined_result.objective),
            "success": bool(refined_result.success),
            "iterations": int(refined_result.iterations),
        }
    return {
        "ok": True,
        "mode": "estimate",
        "lens_kind": lens["kind"],
        "lens_label": model.label,
        "pso": {
            "particles": particles,
            "iterations": iterations,
            "frequency_stride": stride,
            "evaluations": int(result.evaluations),
            "elapsed_seconds": float(result.elapsed_seconds),
            "best_objective": float(result.best_objective),
            "truth_objective": float(problem.chi2(problem.true_vector)),
            "true_snr": float(problem.true_snr()),
            "best_vector": [float(value) for value in result.best_vector],
            "truth_vector": [float(value) for value in problem.true_vector],
            "search_parameters": problem.summary()["parameters"],
            "refined": refined,
            "note": "PSO 是透镜参数搜索；此接口为移动端预览，Bilby/Dynesty 不在小程序内运行。",
        },
        "image": pso_png(result.history, result.best_objective),
        "disclaimer": (
            "真实 PSO 目标函数来自当前频带与 PSD；stride>1 是快速近似，"
            "正式结果请使用完整 Streamlit/Docker 系统。"
        ),
    }


def assert_ready() -> None:
    """Import-time sanity check used by startup smoke tests."""
    if not DETECTOR_KEYS:
        raise RuntimeError("no detector models registered")
