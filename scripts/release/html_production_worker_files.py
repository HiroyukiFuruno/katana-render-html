from __future__ import annotations

import json
import os
import stat
import tempfile
from collections.abc import Sequence
from pathlib import Path
from typing import cast

import html_performance_inventory as inventory_ops
import verify_html_performance_evidence as gate
from html_production_catalog_types import Viewport
from html_production_encoding import encoded
from html_production_pins import FilePin


def worker_attempts_directory(folder: Path, arm: str, pair: int) -> Path:
    gate.require(arm in ("baseline", "candidate"), "unknown performance arm")
    gate.require(pair >= 0, "negative performance pair index")
    return folder / "worker-attempts" / f"{arm}-{pair}"


def worker_sample(stdout: bytes, sample: int, viewport: Viewport) -> gate.JsonObject:
    payload = gate._object(json.loads(stdout, object_pairs_hook=gate.unique_object), "worker sample")
    actual_viewport = gate._object(payload["viewport"], "worker viewport")
    gate.require(gate._integer(payload["sample"], "worker sample id") == sample and actual_viewport == viewport,
                 "worker sample/viewport differs")
    for field in ("width", "height"):
        gate._integer(actual_viewport[field], "worker viewport " + field)
    gate._numeric(actual_viewport["scale"], "worker viewport scale")
    return payload


def write_exclusive(path: Path, value: object) -> FilePin:
    path.parent.mkdir(parents=True, exist_ok=True)
    descriptor, temporary_name = tempfile.mkstemp(prefix=f".{path.name}.", suffix=".tmp",
                                                  dir=path.parent)
    temporary = Path(temporary_name)
    try:
        with os.fdopen(descriptor, "wb") as stream:
            stream.write(encoded(value))
            stream.flush()
            os.fsync(stream.fileno())
        os.link(temporary, path)
    finally:
        temporary.unlink(missing_ok=True)
    return {"path": str(path.resolve()), "sha256": gate.sha256(path)}


def binary_sha_or_none(path: Path, cache: inventory_ops.DigestCache) -> str | None:
    try:
        if path.resolve(strict=True) != path:
            return None
        before = inventory_ops._stamp(path)
        if not stat.S_ISREG(before[2]):
            return None
        return inventory_ops.checked_digest(path, before, cache)
    except (OSError, RuntimeError, ValueError):
        return None


def worker_started_from_lifecycle(path: Path) -> bool | None:
    try:
        lifecycle = gate._object(gate.read_json(path), "worker lifecycle")
        identity = lifecycle.get("identity")
        if not isinstance(identity, dict):
            return None
        pid = identity.get("pid")
    except (OSError, ValueError):
        return None
    return True if type(pid) is int and pid > 0 else None


def _append_worker_attempt_pins(
    destination: list[FilePin], attempts: Sequence[gate.JsonObject],
) -> None:
    destination.extend(cast(FilePin, gate._object(attempt["attemptRecord"], "worker attempt record"))
                      for attempt in attempts)


def _worker_attempt_pins_in(folder: Path) -> list[FilePin]:
    return [{"path": str(path.resolve()), "sha256": gate.sha256(path)}
            for path in sorted(folder.rglob("attempt-*.json"))
            if path.is_file() and not path.is_symlink()]
