from __future__ import annotations

import json

import pytest

from core import experiments
from core.experiments import RunStore, RunStoreError


@pytest.fixture()
def store(isolated_config):
    return RunStore(isolated_config.runs_dir)


def test_create_get_and_update_status(store):
    run = store.create(
        module="waveform",
        name="TaylorF2 smoke",
        description="unit-test record",
        config={"approximant": "TaylorF2", "mass1": 30},
        tags=("smoke",),
    )
    assert run.status == "created"
    assert run.config["approximant"] == "TaylorF2"
    assert store.manifest_path(run.run_id).is_file()
    assert (store.run_dir(run.run_id) / "artifacts").is_dir()

    loaded = store.get(run.run_id)
    assert loaded == run

    updated = store.set_status(run.run_id, "running")
    assert updated.status == "running"
    completed = store.update(run.run_id, status="completed", error=None)
    assert completed.status == "completed"
    assert completed.updated_at >= run.updated_at


def test_config_is_round_tripped_through_json(store):
    run = store.create("environment-check", "json normalise", config={"values": (1, 2)})
    assert run.config == {"values": [1, 2]}
    assert store.get(run.run_id).config == {"values": [1, 2]}


def test_invalid_module_and_empty_name_are_rejected(store):
    with pytest.raises(RunStoreError):
        store.create("bad module", "name")
    with pytest.raises(RunStoreError):
        store.create("waveform", "   ")


def test_invalid_run_ids_and_path_traversal_are_rejected(store):
    run = store.create("waveform", "path test")
    for bad in ("../outside", "a/b", ".", "", "..", "run name"):
        with pytest.raises(RunStoreError):
            store.run_dir(bad)
    for bad in ("../outside.json", "/tmp/absolute.json", "nested/../../outside.json", ""):
        with pytest.raises(RunStoreError):
            store.artifact_path(run.run_id, bad)
    nested = store.artifact_path(run.run_id, "nested/file.json")
    assert nested.parent.name == "nested"


def test_artifact_is_written_registered_and_can_be_replaced(store):
    run = store.create("environment-check", "artifact test")
    artifact = store.save_json_artifact(
        run.run_id,
        "environment.json",
        {"python": "3.11.18", "ok": True},
        description="environment snapshot",
    )
    assert artifact.path == "artifacts/environment.json"
    assert artifact.size_bytes > 0
    target = store.artifact_path(run.run_id, "environment.json")
    assert json.loads(target.read_text(encoding="utf-8")) == {"python": "3.11.18", "ok": True}
    assert store.get(run.run_id).artifacts == (artifact,)

    replaced = store.save_json_artifact(run.run_id, "environment.json", {"ok": False})
    assert len(store.get(run.run_id).artifacts) == 1
    assert replaced.size_bytes > 0
    assert json.loads(target.read_text(encoding="utf-8")) == {"ok": False}


def test_list_runs_sorting_module_filter_and_limit(store, monkeypatch):
    stamps = iter(
        [
            "2026-01-01T00:00:00+00:00",
            "2026-01-02T00:00:00+00:00",
            "2026-01-03T00:00:00+00:00",
        ]
    )
    monkeypatch.setattr(experiments, "utc_now", lambda: next(stamps))
    first = store.create("waveform", "first")
    second = store.create("lens", "second")
    third = store.create("waveform", "third")

    assert [record.run_id for record in store.list_runs()] == [
        third.run_id,
        second.run_id,
        first.run_id,
    ]
    assert [record.run_id for record in store.list_runs(limit=2)] == [
        third.run_id,
        second.run_id,
    ]
    assert [record.run_id for record in store.list_runs(module="waveform")] == [
        third.run_id,
        first.run_id,
    ]
    with pytest.raises(ValueError):
        store.list_runs(limit=0)


def test_corrupt_manifest_is_skipped_by_listing(store):
    good = store.create("waveform", "good")
    broken = store.create("waveform", "broken")
    store.manifest_path(broken.run_id).write_text("{not-json", encoding="utf-8")
    listed = store.list_runs()
    assert [record.run_id for record in listed] == [good.run_id]
    with pytest.raises(RunStoreError):
        store.get(broken.run_id)


def test_invalid_status_is_rejected(store):
    run = store.create("waveform", "status test")
    with pytest.raises(RunStoreError):
        store.set_status(run.run_id, "mystery")


def test_binary_artifact_is_written_and_registered(store):
    run = store.create("waveform", "binary artifact")
    payload = bytes(range(32))
    artifact = store.save_bytes_artifact(
        run.run_id,
        "data/waveform.bin",
        payload,
        kind="npz",
        description="test binary",
    )
    assert artifact.path == "artifacts/data/waveform.bin"
    assert artifact.kind == "npz"
    assert artifact.size_bytes == len(payload)
    assert store.artifact_path(run.run_id, "data/waveform.bin").read_bytes() == payload
    assert store.get(run.run_id).artifacts == (artifact,)
    with pytest.raises(RunStoreError):
        store.save_bytes_artifact(run.run_id, "../escape.bin", payload)
    with pytest.raises(RunStoreError):
        store.save_bytes_artifact(run.run_id, "not-bytes.txt", "text")
