from __future__ import annotations

from pathlib import Path

from core.config import load_config


def _clear_env(monkeypatch) -> None:
    for name in (
        "SPACEGWLENS_ROOT",
        "SPACEGWLENS_DATA_DIR",
        "SPACEGWLENS_RESULTS_DIR",
    ):
        monkeypatch.delenv(name, raising=False)


def test_default_paths_are_relative_to_project_root(tmp_path, monkeypatch):
    _clear_env(monkeypatch)
    config = load_config(project_root=tmp_path)
    assert config.project_root == tmp_path.resolve()
    assert config.data_dir == (tmp_path / "data").resolve()
    assert config.results_dir == (tmp_path / "results").resolve()
    assert config.runs_dir == (tmp_path / "results" / "runs").resolve()
    assert config.docs_dir == tmp_path / "docs"


def test_environment_overrides_are_resolved(tmp_path, monkeypatch):
    _clear_env(monkeypatch)
    monkeypatch.setenv("SPACEGWLENS_DATA_DIR", "custom-data")
    monkeypatch.setenv("SPACEGWLENS_RESULTS_DIR", str(tmp_path / "elsewhere"))
    config = load_config(project_root=tmp_path)
    assert config.data_dir == (tmp_path / "custom-data").resolve()
    assert config.results_dir == (tmp_path / "elsewhere").resolve()


def test_explicit_arguments_win_over_environment(tmp_path, monkeypatch):
    _clear_env(monkeypatch)
    monkeypatch.setenv("SPACEGWLENS_DATA_DIR", str(tmp_path / "env-data"))
    explicit = tmp_path / "explicit-data"
    config = load_config(project_root=tmp_path, data_dir=explicit)
    assert config.data_dir == explicit.resolve()


def test_ensure_directories_creates_all_output_locations(tmp_path, monkeypatch):
    _clear_env(monkeypatch)
    config = load_config(project_root=tmp_path)
    assert not config.data_dir.exists()
    assert not config.results_dir.exists()
    config.ensure_directories()
    assert config.data_dir.is_dir()
    assert config.results_dir.is_dir()
    assert config.runs_dir.is_dir()


def test_project_root_environment_variable(tmp_path, monkeypatch):
    _clear_env(monkeypatch)
    monkeypatch.setenv("SPACEGWLENS_ROOT", str(tmp_path))
    config = load_config()
    assert config.project_root == tmp_path.resolve()
    assert config.data_dir == (tmp_path / "data").resolve()
