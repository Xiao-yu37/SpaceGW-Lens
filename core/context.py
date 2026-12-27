"""Dependency assembly for the Streamlit pages."""
from __future__ import annotations

from dataclasses import dataclass

from .config import AppConfig, load_config
from .environment import EnvironmentReport, collect_environment
from .experiments import RunStore


@dataclass(frozen=True)
class AppContext:
    config: AppConfig
    run_store: RunStore
    environment: EnvironmentReport


def build_context(config: AppConfig | None = None) -> AppContext:
    resolved = config or load_config()
    resolved.ensure_directories()
    return AppContext(
        config=resolved,
        run_store=RunStore(resolved.runs_dir),
        environment=collect_environment(resolved.project_root),
    )
