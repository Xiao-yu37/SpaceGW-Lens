"""Unified application configuration and path resolution.

No developer-specific absolute path is embedded in the source.  Paths come from
the repository location by default and can be overridden with environment
variables for local runs, CI, or Docker.
"""
from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path

from . import PROJECT_NAME, __version__

_ROOT_ENV = "SPACEGWLENS_ROOT"
_DATA_ENV = "SPACEGWLENS_DATA_DIR"
_RESULTS_ENV = "SPACEGWLENS_RESULTS_DIR"


def default_project_root() -> Path:
    """Return the repository root that contains this package."""
    return Path(__file__).resolve().parents[1]


def _resolve_path(value: str | Path, base: Path) -> Path:
    path = Path(value).expanduser()
    if not path.is_absolute():
        path = base / path
    return path.resolve()


@dataclass(frozen=True)
class AppConfig:
    """Immutable application paths and metadata."""

    project_root: Path
    data_dir: Path
    results_dir: Path
    docs_dir: Path
    runs_dir_name: str = "runs"

    @property
    def runs_dir(self) -> Path:
        return self.results_dir / self.runs_dir_name

    @property
    def project_name(self) -> str:
        return PROJECT_NAME

    @property
    def version(self) -> str:
        return __version__

    def ensure_directories(self) -> None:
        """Create user-data directories; these are intentionally not tracked by Git."""
        self.data_dir.mkdir(parents=True, exist_ok=True)
        self.results_dir.mkdir(parents=True, exist_ok=True)
        self.runs_dir.mkdir(parents=True, exist_ok=True)


def load_config(
    project_root: str | Path | None = None,
    data_dir: str | Path | None = None,
    results_dir: str | Path | None = None,
) -> AppConfig:
    """Resolve the configuration.

    Precedence is explicit argument, then environment variable, then the
    repository-relative default.  Relative environment values are resolved
    against the project root so that the application behaves the same no matter
    which directory a launcher happens to use.
    """
    root_source = project_root or os.environ.get(_ROOT_ENV) or default_project_root()
    root = _resolve_path(root_source, Path.cwd())

    data_source = data_dir or os.environ.get(_DATA_ENV) or (root / "data")
    results_source = results_dir or os.environ.get(_RESULTS_ENV) or (root / "results")

    return AppConfig(
        project_root=root,
        data_dir=_resolve_path(data_source, root),
        results_dir=_resolve_path(results_source, root),
        docs_dir=root / "docs",
    )
