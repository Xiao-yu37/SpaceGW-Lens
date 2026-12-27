from __future__ import annotations

import json
import platform

from core.environment import PACKAGE_SPECS, collect_environment, probe_packages


def test_package_specs_are_unique_and_cover_runtime_requirements():
    keys = [spec.key for spec in PACKAGE_SPECS]
    assert len(keys) == len(set(keys))
    required = {spec.key for spec in PACKAGE_SPECS if spec.required}
    assert {
        "numpy",
        "scipy",
        "matplotlib",
        "pandas",
        "h5py",
        "pycbc",
        "lalsuite",
        "bilby",
        "dynesty",
        "streamlit",
        "plotly",
    }.issubset(required)


def test_probe_returns_consistent_status_objects():
    statuses = probe_packages()
    assert len(statuses) == len(PACKAGE_SPECS)
    by_key = {status.key: status for status in statuses}
    assert by_key["numpy"].available
    assert by_key["numpy"].version
    assert by_key["lalsuite"].module == "lal"


def test_collect_environment_is_json_serialisable_and_matches_python(tmp_path):
    report = collect_environment(tmp_path)
    payload = report.to_dict()
    encoded = json.dumps(payload, ensure_ascii=False)
    assert "python_version" in encoded
    assert report.python_version == platform.python_version()
    assert report.project_version == "0.7.0"
    assert report.python_supported is True
    assert report.missing_required == ()


def test_environment_is_ready_with_required_packages():
    report = collect_environment()
    assert report.ready
