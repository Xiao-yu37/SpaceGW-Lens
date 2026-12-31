"""Starlette HTTP API for the SpaceGW-Lens WeChat Mini Program.

Run locally:
    .venv/bin/uvicorn server.app:app --host 0.0.0.0 --port 8720

The API intentionally reuses the project's real Python core.  It is not a
mock JSON layer and it does not ship fabricated precomputed answers.
"""
from __future__ import annotations

import logging
from typing import Any, Callable

from starlette.applications import Starlette
from starlette.concurrency import run_in_threadpool
from starlette.middleware.cors import CORSMiddleware
from starlette.requests import Request
from starlette.responses import JSONResponse
from starlette.routing import Route

from .compute import (
    compute_estimate,
    compute_lens,
    compute_overview,
    compute_snr,
    compute_waveform,
)

LOGGER = logging.getLogger("spacegw.api")

THEORY = [
    {
        "id": "waveform",
        "title": "波形生成",
        "body": (
            "PyCBC/LALSuite 生成真实双黑洞频域/时域波形。IMR/EOB 模板默认采用 "
            "f_final 至少 4×f_ISCO 的频率扩展策略，用于延伸到并合/铃宕附近；"
            "这不是所有模板完整覆盖铃宕的物理保证。PN 模板保持旋近近似。"
        ),
    },
    {
        "id": "lensing",
        "title": "点质量波光学",
        "body": (
            "Takahashi & Nakamura (2003) Eq. (17) 的 Gamma/Kummer 级数；"
            "数值不可靠时使用 80 位 mpmath Eq. (17) 基准，高频几何极限仅在 "
            "w>300 且 w y²>1000 时使用。SIS 使用 Matsunaga-Yamamoto 级数。"
        ),
        "formula": (
            "F(w,y) = exp(πw/4 + iw/2 [ln(w/2) - 2φ_m])\n"
            "       × Γ(1 - iw/2) × 1F1(iw/2; 1; iw y²/2)\n"
            "w = 8π G M_L f / c³"
        ),
    },
    {
        "id": "snr",
        "title": "PSD 加权 SNR",
        "body": (
            "4·Σ(|h|²/S_n)·Δf，单侧天空/偏振平均有效 PSD。当前是源端单通道有效 "
            "SNR，不含逐源天线方向图或完整 TDI 波形响应。"
        ),
        "formula": "ρ² = 4 Σ |h(f)|² / S_n(f) · Δf",
    },
    {
        "id": "estimation",
        "title": "参数估计",
        "body": (
            "PSO / RT-PSO-BR 使用同一预算做二维透镜参数搜索；Bilby+Dynesty "
            "在完整系统中进行真实后验采样。小程序只提供 PSO 预览，不伪造后验。"
        ),
    },
    {
        "id": "detectors",
        "title": "探测器",
        "body": "LISA SciRD、太极、天琴及自定义 LISA-like 有效 PSD；不含完整 TDI 响应。",
    },
]


async def health(_request: Request) -> JSONResponse:
    return JSONResponse(
        {
            "ok": True,
            "service": "spacegw-lens-api",
            "version": "0.7.0",
            "mode": "real-computation",
        }
    )


async def root(_request: Request) -> JSONResponse:
    return JSONResponse(
        {
            "service": "SpaceGW-Lens Mini Program API",
            "docs": "GET /health, GET /api/overview, GET /api/theory, POST /api/waveform, "
            "POST /api/lens, POST /api/snr, POST /api/estimate",
            "note": "All compute endpoints use the project's real Python core.",
        }
    )


async def overview(_request: Request) -> JSONResponse:
    try:
        return JSONResponse(await run_in_threadpool(compute_overview))
    except Exception as exc:  # pragma: no cover - defensive
        LOGGER.exception("overview failed")
        return JSONResponse({"ok": False, "error": f"{type(exc).__name__}: {exc}"}, status_code=500)


async def theory(_request: Request) -> JSONResponse:
    return JSONResponse({"ok": True, "sections": THEORY})


async def _post(request: Request, operation: Callable[[dict[str, Any]], dict[str, Any]]) -> JSONResponse:
    try:
        payload = await request.json()
        if not isinstance(payload, dict):
            raise ValueError("request body must be a JSON object")
    except ValueError as exc:
        return JSONResponse({"ok": False, "error": str(exc)}, status_code=400)
    try:
        result = await run_in_threadpool(operation, payload)
        return JSONResponse(result)
    except ValueError as exc:
        return JSONResponse({"ok": False, "error": str(exc)}, status_code=400)
    except Exception as exc:
        LOGGER.exception("compute endpoint failed")
        return JSONResponse(
            {"ok": False, "error": f"{type(exc).__name__}: {exc}"},
            status_code=500,
        )


async def waveform(request: Request) -> JSONResponse:
    return await _post(request, compute_waveform)


async def lens(request: Request) -> JSONResponse:
    return await _post(request, compute_lens)


async def snr(request: Request) -> JSONResponse:
    return await _post(request, compute_snr)


async def estimate(request: Request) -> JSONResponse:
    return await _post(request, compute_estimate)


routes = [
    Route("/", root, methods=["GET"]),
    Route("/health", health, methods=["GET"]),
    Route("/api/overview", overview, methods=["GET"]),
    Route("/api/theory", theory, methods=["GET"]),
    Route("/api/waveform", waveform, methods=["POST"]),
    Route("/api/lens", lens, methods=["POST"]),
    Route("/api/snr", snr, methods=["POST"]),
    Route("/api/estimate", estimate, methods=["POST"]),
]

app = Starlette(routes=routes)
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)
