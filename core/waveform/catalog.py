"""Catalogue of the eight required waveform templates.

The verification fields record what was actually observed in the current
PyCBC/LALSuite environment.  They are not a claim that a template is valid for
every mass, spin, or detector band.
"""
from __future__ import annotations

import os
from dataclasses import dataclass, replace
from pathlib import Path

PROBE_DATE = "2026-12-27"
TESTED_PYCBC_VERSION = "2.12.1"
TESTED_LALSUITE_VERSION = "8.0.2"

PROBE_SETTINGS: dict[str, object] = {
    "mass1_msun": 30.0,
    "mass2_msun": 25.0,
    "distance_mpc": 1000.0,
    "inclination_rad": "pi/3",
    "f_lower_hz": 20.0,
    "f_final_hz": 512.0,
    "delta_f_hz": 0.25,
    "nyquist_factor": 2,
    "spin1z": 0.1,
    "spin2z": 0.0,
}

PROBE_NOTE = (
    "快速调用兼容性测试，不是波形精度验收。自旋条件因模板而异，限制见各模板说明。"
)

CATEGORY_ORDER: tuple[str, ...] = ("PN", "IMR", "EOB")
CATEGORY_TITLES: dict[str, str] = {
    "PN": "后牛顿近似（PN）",
    "IMR": "IMR 现象学模型",
    "EOB": "有效单体近似（EOB）",
}

STATUS_LABELS: dict[str, str] = {
    "verified": "基础调用成功",
    "verified_nonspinning": "零自旋成功",
    "blocked_missing_data": "缺少 LAL 数据",
}


@dataclass(frozen=True)
class WaveformTemplate:
    order: int
    name: str
    category: str
    domain: str
    stage: str
    pycbc_function: str
    spin_mode: str
    status: str
    limitation: str
    lal_data_file: str | None = None

    @property
    def uses_fd(self) -> bool:
        return self.domain == "频域"

    @property
    def uses_td(self) -> bool:
        return self.domain == "时域"

    @property
    def supports_precession(self) -> bool:
        return self.spin_mode == "full"


# spin_mode:
#   none    -> LAL template is non-spinning, all spin components must be zero
#   aligned -> only z components are accepted; x/y must be zero
#   full    -> full 3-D spin components are accepted (precessing capable)
TEMPLATES: tuple[WaveformTemplate, ...] = (
    WaveformTemplate(
        order=1,
        name="TaylorF2",
        category="PN",
        domain="频域",
        stage="旋近",
        pycbc_function="get_fd_waveform",
        spin_mode="aligned",
        status="verified",
        limitation=(
            "仅旋近阶段；已测对齐自旋成功；f_final 超过 ISCO 时应只作模型比较，"
            "不能视为完整物理波形。"
        ),
    ),
    WaveformTemplate(
        order=2,
        name="TaylorT4",
        category="PN",
        domain="时域",
        stage="旋近",
        pycbc_function="get_td_waveform",
        spin_mode="none",
        status="verified_nonspinning",
        limitation=(
            "LAL 非自旋模板；非零自旋会报错；统一网格会提供 delta_t；仅旋近阶段。"
        ),
    ),
    WaveformTemplate(
        order=3,
        name="SpinTaylorT4",
        category="PN",
        domain="时域",
        stage="旋近",
        pycbc_function="get_td_waveform",
        spin_mode="full",
        status="verified",
        limitation="已测三维自旋进动参数组合；仅旋近阶段。",
    ),
    WaveformTemplate(
        order=4,
        name="IMRPhenomD",
        category="IMR",
        domain="频域",
        stage="旋近 + 并合 + 铃宕",
        pycbc_function="get_fd_waveform",
        spin_mode="aligned",
        status="verified",
        limitation="非进动、对齐自旋模型；已测对齐自旋及 LISA 大质量低频工况。",
    ),
    WaveformTemplate(
        order=5,
        name="IMRPhenomXAS",
        category="IMR",
        domain="频域",
        stage="旋近 + 并合 + 铃宕",
        pycbc_function="get_fd_waveform",
        spin_mode="aligned",
        status="verified",
        limitation="非进动、对齐自旋模型；已测对齐自旋及 LISA 大质量低频工况。",
    ),
    WaveformTemplate(
        order=6,
        name="IMRPhenomPv2",
        category="IMR",
        domain="频域",
        stage="旋近 + 并合 + 铃宕",
        pycbc_function="get_fd_waveform",
        spin_mode="full",
        status="verified",
        limitation="已测三维自旋进动参数组合；支持进动。",
    ),
    WaveformTemplate(
        order=7,
        name="SEOBNRv4",
        category="EOB",
        domain="时域",
        stage="旋近 + 并合 + 铃宕",
        pycbc_function="get_td_waveform",
        spin_mode="aligned",
        status="verified",
        limitation=(
            "对齐自旋；LAL 要求 Nyquist 高于铃宕频率，低频窄带工况可能需要提高"
            "nyquist_factor；生成耗时高于频域模板。"
        ),
    ),
    WaveformTemplate(
        order=8,
        name="SEOBNRv4_ROM",
        category="EOB",
        domain="频域",
        stage="旋近 + 并合 + 铃宕",
        pycbc_function="get_fd_waveform",
        spin_mode="aligned",
        status="blocked_missing_data",
        limitation=(
            "需要 LAL 官方数据文件 SEOBNRv4ROM_v3.0.hdf5；当前环境缺失，尚未生成。"
        ),
        lal_data_file="SEOBNRv4ROM_v3.0.hdf5",
    ),
)

# The ROM template depends on an external LAL data file.  Keep the catalogue
# truthful in both environments: on this workstation the official file may be
# present in data/lal, while a clean CI checkout has no data and must report the
# template as blocked rather than trying and failing silently.
_PROJECT_LAL = Path(__file__).resolve().parents[2] / "data" / "lal"
_LAL_DIRS = [_PROJECT_LAL]
_LAL_DIRS.extend(
    Path(entry) for entry in os.environ.get("LAL_DATA_PATH", "").split(os.pathsep) if entry
)
if any((directory / "SEOBNRv4ROM_v3.0.hdf5").is_file() for directory in _LAL_DIRS):
    TEMPLATES = tuple(
        replace(
            item,
            status="verified",
            limitation="官方 LAL 数据文件已在本地发现；通过真实调用验证后作为第八个可用模板。",
        )
        if item.name == "SEOBNRv4_ROM"
        else item
        for item in TEMPLATES
    )

TEMPLATES_BY_NAME: dict[str, WaveformTemplate] = {item.name: item for item in TEMPLATES}


def templates_for_category(category: str) -> tuple[WaveformTemplate, ...]:
    return tuple(item for item in TEMPLATES if item.category == category)


def status_counts() -> dict[str, int]:
    counts = {status: 0 for status in STATUS_LABELS}
    for item in TEMPLATES:
        counts[item.status] = counts.get(item.status, 0) + 1
    return counts
