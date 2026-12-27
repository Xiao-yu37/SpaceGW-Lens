"""File-backed experiment records with atomic JSON writes and safe paths."""
from __future__ import annotations

import json
import os
import re
import uuid
from dataclasses import asdict, dataclass, replace
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

RUN_STATUSES = ("created", "running", "completed", "failed", "cancelled")
_RUN_ID_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._-]{0,127}$")
_MODULE_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._-]{0,127}$")
_UNSET = object()


class RunStoreError(ValueError):
    """Raised for invalid run identifiers, manifests, or artifact paths."""


def utc_now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def _normalise_json(value: Any) -> Any:
    """Round-trip through JSON so the in-memory record equals its on-disk form."""
    try:
        return json.loads(json.dumps(value, ensure_ascii=False))
    except (TypeError, ValueError) as exc:
        raise RunStoreError(f"value is not JSON serializable: {exc}") from exc


@dataclass(frozen=True)
class ArtifactRecord:
    path: str
    kind: str
    description: str
    created_at: str
    size_bytes: int

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)

    @classmethod
    def from_dict(cls, payload: dict[str, Any]) -> "ArtifactRecord":
        try:
            return cls(
                path=str(payload["path"]),
                kind=str(payload.get("kind", "file")),
                description=str(payload.get("description", "")),
                created_at=str(payload["created_at"]),
                size_bytes=int(payload.get("size_bytes", 0)),
            )
        except (KeyError, TypeError, ValueError) as exc:
            raise RunStoreError(f"invalid artifact record: {exc}") from exc


@dataclass(frozen=True)
class RunRecord:
    run_id: str
    module: str
    name: str
    description: str
    status: str
    tags: tuple[str, ...]
    created_at: str
    updated_at: str
    config: dict[str, Any]
    artifacts: tuple[ArtifactRecord, ...] = ()
    error: str | None = None
    schema_version: int = 1

    def to_manifest(self) -> dict[str, Any]:
        payload = asdict(self)
        payload["tags"] = list(self.tags)
        payload["artifacts"] = [artifact.to_dict() for artifact in self.artifacts]
        return payload

    @classmethod
    def from_manifest(cls, payload: dict[str, Any]) -> "RunRecord":
        if not isinstance(payload, dict):
            raise RunStoreError("manifest root must be a JSON object")
        run_id = payload.get("run_id")
        if not isinstance(run_id, str) or not _RUN_ID_RE.fullmatch(run_id):
            raise RunStoreError("manifest has an invalid run_id")
        module = payload.get("module")
        if not isinstance(module, str) or not _MODULE_RE.fullmatch(module):
            raise RunStoreError("manifest has an invalid module")
        status = payload.get("status")
        if status not in RUN_STATUSES:
            raise RunStoreError(f"manifest has an invalid status: {status!r}")
        config = payload.get("config", {})
        if not isinstance(config, dict):
            raise RunStoreError("manifest config must be a JSON object")
        tags_payload = payload.get("tags", [])
        if not isinstance(tags_payload, list):
            raise RunStoreError("manifest tags must be a list")
        artifacts_payload = payload.get("artifacts", [])
        if not isinstance(artifacts_payload, list):
            raise RunStoreError("manifest artifacts must be a list")
        try:
            created_at = str(payload["created_at"])
            updated_at = str(payload.get("updated_at", created_at))
            name = str(payload["name"])
            description = str(payload.get("description", ""))
            schema_version = int(payload.get("schema_version", 1))
        except (KeyError, TypeError, ValueError) as exc:
            raise RunStoreError(f"invalid required manifest field: {exc}") from exc
        return cls(
            run_id=run_id,
            module=module,
            name=name,
            description=description,
            status=status,
            tags=tuple(str(tag) for tag in tags_payload),
            created_at=created_at,
            updated_at=updated_at,
            config=_normalise_json(config),
            artifacts=tuple(
                ArtifactRecord.from_dict(item) for item in artifacts_payload
            ),
            error=None if payload.get("error") is None else str(payload["error"]),
            schema_version=schema_version,
        )


class RunStore:
    """Manage immutable run identifiers and mutable run manifests."""

    def __init__(self, runs_dir: Path):
        self.runs_dir = Path(runs_dir)

    # ------------------------------------------------------------------ paths
    def run_dir(self, run_id: str) -> Path:
        if not isinstance(run_id, str) or not _RUN_ID_RE.fullmatch(run_id):
            raise RunStoreError(f"invalid run_id: {run_id!r}")
        root = self.runs_dir.resolve()
        target = (self.runs_dir / run_id).resolve()
        if target.parent != root:
            raise RunStoreError(f"run path escapes the runs directory: {run_id!r}")
        return target

    def manifest_path(self, run_id: str) -> Path:
        return self.run_dir(run_id) / "manifest.json"

    def artifact_path(self, run_id: str, relative_path: str) -> Path:
        run_root = self.run_dir(run_id).resolve()
        artifacts_root = (run_root / "artifacts").resolve()
        if not isinstance(relative_path, str) or not relative_path:
            raise RunStoreError("artifact path must be a non-empty string")
        relative = Path(relative_path)
        if relative.is_absolute() or any(part in ("..", ".") for part in relative.parts):
            raise RunStoreError(f"invalid artifact path: {relative_path!r}")
        target = (artifacts_root / relative).resolve()
        if target == artifacts_root or artifacts_root not in target.parents:
            raise RunStoreError(f"artifact path escapes the artifacts directory: {relative_path!r}")
        return target

    # ------------------------------------------------------------------ create
    def create(
        self,
        module: str,
        name: str,
        config: dict[str, Any] | None = None,
        description: str = "",
        tags: tuple[str, ...] | list[str] = (),
    ) -> RunRecord:
        if not isinstance(module, str) or not _MODULE_RE.fullmatch(module):
            raise RunStoreError(f"invalid module: {module!r}")
        if not isinstance(name, str) or not name.strip():
            raise RunStoreError("run name must be non-empty")
        config_payload = _normalise_json(config or {})
        if not isinstance(config_payload, dict):
            raise RunStoreError("run config must be a JSON object")
        tags_payload = tuple(str(tag) for tag in tags)
        now = utc_now()
        slug = re.sub(r"[^a-z0-9]+", "-", name.lower()).strip("-")[:32] or "run"
        run_id = ""
        for _ in range(20):
            candidate = f"{datetime.now(timezone.utc):%Y%m%dT%H%M%SZ}-{slug}-{uuid.uuid4().hex[:6]}"
            if not (self.runs_dir / candidate).exists():
                run_id = candidate
                break
        if not run_id:
            raise RunStoreError("could not allocate a unique run_id")
        record = RunRecord(
            run_id=run_id,
            module=module,
            name=name.strip(),
            description=description.strip(),
            status="created",
            tags=tags_payload,
            created_at=now,
            updated_at=now,
            config=config_payload,
        )
        run_root = self.run_dir(run_id)
        run_root.mkdir(parents=True, exist_ok=False)
        (run_root / "artifacts").mkdir()
        self._write_manifest(record)
        return record

    def get(self, run_id: str) -> RunRecord:
        path = self.manifest_path(run_id)
        if not path.is_file():
            raise RunStoreError(f"run not found: {run_id!r}")
        try:
            payload = json.loads(path.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError) as exc:
            raise RunStoreError(f"could not read manifest for {run_id!r}: {exc}") from exc
        return RunRecord.from_manifest(payload)

    def list_runs(
        self,
        limit: int | None = None,
        module: str | None = None,
    ) -> list[RunRecord]:
        if limit is not None and limit < 1:
            raise ValueError("limit must be positive or None")
        if not self.runs_dir.is_dir():
            return []
        records: list[RunRecord] = []
        for child in self.runs_dir.iterdir():
            if not child.is_dir():
                continue
            try:
                record = self.get(child.name)
            except RunStoreError:
                # A damaged record must not make the home page unusable.
                continue
            if module is not None and record.module != module:
                continue
            records.append(record)
        records.sort(key=lambda record: (record.created_at, record.run_id), reverse=True)
        if limit is not None:
            records = records[:limit]
        return records

    # ------------------------------------------------------------------ update
    def update(
        self,
        run_id: str,
        *,
        status: str | None = None,
        name: str | None = None,
        description: str | None = None,
        config: dict[str, Any] | None = None,
        tags: tuple[str, ...] | list[str] | None = None,
        error: str | None | object = _UNSET,
    ) -> RunRecord:
        current = self.get(run_id)
        replacements: dict[str, Any] = {}
        if status is not None:
            if status not in RUN_STATUSES:
                raise RunStoreError(f"invalid status: {status!r}")
            replacements["status"] = status
        if name is not None:
            if not name.strip():
                raise RunStoreError("run name must be non-empty")
            replacements["name"] = name.strip()
        if description is not None:
            replacements["description"] = description.strip()
        if config is not None:
            normalized = _normalise_json(config)
            if not isinstance(normalized, dict):
                raise RunStoreError("run config must be a JSON object")
            replacements["config"] = normalized
        if tags is not None:
            replacements["tags"] = tuple(str(tag) for tag in tags)
        if error is not _UNSET:
            replacements["error"] = None if error is None else str(error)
        replacements["updated_at"] = utc_now()
        updated = replace(current, **replacements)
        self._write_manifest(updated)
        return updated

    def set_status(self, run_id: str, status: str, *, error: str | None = _UNSET) -> RunRecord:
        return self.update(run_id, status=status, error=error)

    # --------------------------------------------------------------- artifacts
    def save_json_artifact(
        self,
        run_id: str,
        relative_path: str,
        payload: Any,
        *,
        kind: str = "json",
        description: str = "",
    ) -> ArtifactRecord:
        target = self.artifact_path(run_id, relative_path)
        normalized = _normalise_json(payload)
        target.parent.mkdir(parents=True, exist_ok=True)
        text = json.dumps(normalized, ensure_ascii=False, indent=2) + "\n"
        self._atomic_write_text(target, text)
        return self._register_artifact(run_id, relative_path, target, kind, description)

    def save_bytes_artifact(
        self,
        run_id: str,
        relative_path: str,
        payload: bytes,
        *,
        kind: str = "binary",
        description: str = "",
    ) -> ArtifactRecord:
        target = self.artifact_path(run_id, relative_path)
        if not isinstance(payload, (bytes, bytearray, memoryview)):
            raise RunStoreError("binary artifact payload must be bytes-like")
        target.parent.mkdir(parents=True, exist_ok=True)
        self._atomic_write_bytes(target, bytes(payload))
        return self._register_artifact(run_id, relative_path, target, kind, description)

    def _register_artifact(
        self,
        run_id: str,
        relative_path: str,
        target: Path,
        kind: str,
        description: str,
    ) -> ArtifactRecord:
        artifact = ArtifactRecord(
            path=Path("artifacts", relative_path).as_posix(),
            kind=kind,
            description=description,
            created_at=utc_now(),
            size_bytes=target.stat().st_size,
        )
        record = self.get(run_id)
        kept = tuple(item for item in record.artifacts if item.path != artifact.path)
        updated = replace(record, artifacts=kept + (artifact,), updated_at=utc_now())
        self._write_manifest(updated)
        return artifact

    # ------------------------------------------------------------------ helpers
    def _write_manifest(self, record: RunRecord) -> None:
        path = self.manifest_path(record.run_id)
        path.parent.mkdir(parents=True, exist_ok=True)
        text = json.dumps(record.to_manifest(), ensure_ascii=False, indent=2) + "\n"
        self._atomic_write_text(path, text)

    @staticmethod
    def _atomic_write_text(path: Path, text: str) -> None:
        temporary = path.with_name(f".{path.name}.{uuid.uuid4().hex}.tmp")
        try:
            with temporary.open("w", encoding="utf-8", newline="\n") as handle:
                handle.write(text)
                handle.flush()
                os.fsync(handle.fileno())
            os.replace(temporary, path)
        finally:
            if temporary.exists():
                temporary.unlink(missing_ok=True)

    @staticmethod
    def _atomic_write_bytes(path: Path, payload: bytes) -> None:
        temporary = path.with_name(f".{path.name}.{uuid.uuid4().hex}.tmp")
        try:
            with temporary.open("wb") as handle:
                handle.write(payload)
                handle.flush()
                os.fsync(handle.fileno())
            os.replace(temporary, path)
        finally:
            if temporary.exists():
                temporary.unlink(missing_ok=True)
