"""Runtime environment snapshot.

The probe uses package metadata and import finders only.  It intentionally does
not import heavy or historically unstable extension modules such as
FastLISAResponse merely to display their versions.
"""
from __future__ import annotations

import importlib.metadata as importlib_metadata
import importlib.util as importlib_util
import os
import platform
import shutil
import subprocess
import sys
from dataclasses import asdict, dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from . import PROJECT_NAME, __version__


@dataclass(frozen=True)
class PackageSpec:
    key: str
    distribution: str
    module: str
    required: bool
    role: str


@dataclass(frozen=True)
class PackageStatus:
    key: str
    distribution: str
    module: str
    required: bool
    role: str
    available: bool
    version: str | None


@dataclass(frozen=True)
class EnvironmentReport:
    project_name: str
    project_version: str
    captured_at_utc: str
    python_version: str
    python_executable: str
    python_supported: bool
    platform: str
    platform_system: str
    platform_release: str
    cpu_count: int | None
    packages: tuple[PackageStatus, ...]
    git_commit: str | None
    git_dirty: bool | None
    lal_data_path: str | None

    @property
    def missing_required(self) -> tuple[str, ...]:
        return tuple(p.key for p in self.packages if p.required and not p.available)

    @property
    def ready(self) -> bool:
        return self.python_supported and not self.missing_required

    def to_dict(self) -> dict[str, Any]:
        payload = asdict(self)
        payload["missing_required"] = list(self.missing_required)
        payload["ready"] = self.ready
        return payload


PACKAGE_SPECS: tuple[PackageSpec, ...] = (
    PackageSpec("numpy", "numpy", "numpy", True, "数组与数值计算"),
    PackageSpec("scipy", "scipy", "scipy", True, "数值积分与信号处理"),
    PackageSpec("matplotlib", "matplotlib", "matplotlib", True, "静态科研绘图"),
    PackageSpec("pandas", "pandas", "pandas", True, "表格数据处理"),
    PackageSpec("h5py", "h5py", "h5py", True, "HDF5 数据读写"),
    PackageSpec("pycbc", "pycbc", "pycbc", True, "引力波波形与分析"),
    PackageSpec("lalsuite", "lalsuite", "lal", True, "LALSuite 底层物理计算"),
    PackageSpec("bilby", "bilby", "bilby", True, "贝叶斯推断"),
    PackageSpec("dynesty", "dynesty", "dynesty", True, "嵌套采样"),
    PackageSpec("streamlit", "streamlit", "streamlit", True, "交互式网页界面"),
    PackageSpec("plotly", "plotly", "plotly", True, "交互式图表"),
    PackageSpec("lisainstrument", "lisainstrument", "lisainstrument", False, "LISA 仪器/噪声模拟"),
    PackageSpec("lisaorbits", "lisaorbits", "lisaorbits", False, "LISA 轨道"),
    PackageSpec("lisagwresponse", "lisagwresponse", "lisagwresponse", False, "LISA 响应"),
    PackageSpec("pytdi", "pytdi", "pytdi", False, "TDI 处理"),
    PackageSpec("lisaanalysistools", "lisaanalysistools", "lisaanalysistools", False, "LISA 分析工具"),
    PackageSpec("fastlisaresponse", "fastlisaresponse", "fastlisaresponse", False, "LISA 响应加速（首版不依赖）"),
    PackageSpec("astropy", "astropy", "astropy", True, "天体物理工具（PyCBC PSD 常量）"),
    PackageSpec("healpy", "healpy", "healpy", False, "球面数据处理"),
    PackageSpec("numba", "numba", "numba", False, "JIT 加速"),
    PackageSpec("corner", "corner", "corner", False, "后验 corner plot"),
    PackageSpec("mpmath", "mpmath", "mpmath", True, "任意精度数值计算（SIS 级数）"),
    PackageSpec("joblib", "joblib", "joblib", False, "并行任务"),
    PackageSpec("pytest", "pytest", "pytest", False, "自动化测试（开发依赖）"),
)


def _module_available(module: str) -> bool:
    try:
        return importlib_util.find_spec(module) is not None
    except (ImportError, ModuleNotFoundError, ValueError):
        return False


def _distribution_version(distribution: str) -> str | None:
    try:
        return importlib_metadata.version(distribution)
    except importlib_metadata.PackageNotFoundError:
        return None


def probe_packages(specs: tuple[PackageSpec, ...] = PACKAGE_SPECS) -> tuple[PackageStatus, ...]:
    statuses: list[PackageStatus] = []
    for spec in specs:
        available = _module_available(spec.module)
        version = _distribution_version(spec.distribution) if available else None
        statuses.append(
            PackageStatus(
                key=spec.key,
                distribution=spec.distribution,
                module=spec.module,
                required=spec.required,
                role=spec.role,
                available=available,
                version=version,
            )
        )
    return tuple(statuses)


def _git_state(project_root: Path) -> tuple[str | None, bool | None]:
    if not (project_root / ".git").exists() or shutil.which("git") is None:
        return None, None
    common = ["git", "-C", str(project_root)]
    try:
        commit_proc = subprocess.run(
            common + ["rev-parse", "--short", "HEAD"],
            capture_output=True,
            text=True,
            timeout=5,
        )
        commit = commit_proc.stdout.strip() if commit_proc.returncode == 0 else None
        status_proc = subprocess.run(
            common + ["status", "--porcelain"],
            capture_output=True,
            text=True,
            timeout=5,
        )
        dirty = bool(status_proc.stdout.strip()) if status_proc.returncode == 0 else None
    except (OSError, subprocess.SubprocessError):
        return None, None
    return commit or None, dirty


def collect_environment(project_root: Path | None = None) -> EnvironmentReport:
    """Build a JSON-safe snapshot of the current interpreter and dependencies."""
    root = (project_root or Path(__file__).resolve().parents[1]).resolve()
    commit, dirty = _git_state(root)
    python_supported = sys.version_info >= (3, 11)
    return EnvironmentReport(
        project_name=PROJECT_NAME,
        project_version=__version__,
        captured_at_utc=datetime.now(timezone.utc).isoformat(timespec="seconds"),
        python_version=platform.python_version(),
        python_executable=sys.executable,
        python_supported=python_supported,
        platform=platform.platform(),
        platform_system=platform.system(),
        platform_release=platform.release(),
        cpu_count=os.cpu_count(),
        packages=probe_packages(),
        git_commit=commit,
        git_dirty=dirty,
        lal_data_path=os.environ.get("LAL_DATA_PATH") or None,
    )
