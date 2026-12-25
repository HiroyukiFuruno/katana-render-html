from __future__ import annotations

import hashlib
import json
import os
import stat
from collections.abc import Mapping
from pathlib import Path

import html_performance_inventory as inventory_ops
import verify_html_performance_evidence as gate
from html_production_pins import FilePin
from html_production_process_contract import _environment_sha256

WORKER_METADATA_KEYS = frozenset({"KRR_PERF_RUSTC", "KRR_PERF_CARGO",
    "KRR_PERF_ENVIRONMENT_SHA256", "KRR_PERF_LOCK_PATH", "KRR_PERF_SOURCE_SNAPSHOT_PATH"})


def _worker_key_names_sha256(names: list[str]) -> str:
    raw = json.dumps(names, separators=(",", ":"), ensure_ascii=False)
    return hashlib.sha256(raw.encode()).hexdigest()


def _worker_environment_projection(environment: Mapping[str, str]) -> gate.JsonObject:
    gate.require(WORKER_METADATA_KEYS <= environment.keys(), "worker metadata environment is incomplete")
    keys = sorted(environment)
    metadata = {key: environment[key] for key in sorted(WORKER_METADATA_KEYS)}
    non_metadata = {key: value for key, value in environment.items() if key not in WORKER_METADATA_KEYS}
    return {"actualEnvironmentSha256": _environment_sha256(environment), "keyNames": keys,
            "keyNamesSha256": _worker_key_names_sha256(keys),
            "nonMetadataEnvironmentSha256": _environment_sha256(non_metadata),
            "metadataKeys": sorted(WORKER_METADATA_KEYS),
            "metadataValuesSha256": _environment_sha256(metadata)}


def _worker_runtime_identity(path_text: str) -> gate.JsonObject:
    path = Path(path_text)
    gate.require(path.is_absolute() and str(path) == path_text and path.resolve(strict=True) == path,
                 "worker executable path is not canonical")
    before = inventory_ops._stamp(path)
    gate.require(stat.S_ISREG(before[2]) and before[2] & 0o111 != 0,
                 "worker executable is not an executable regular file")
    checksum = gate.sha256(path)
    gate.require(inventory_ops._stamp(path) == before, "worker executable changed during observation")
    return {"path": path_text, "sha256": checksum, "size": before[3],
            "device": before[0], "inode": before[1], "mode": before[2],
            "mtimeNs": str(before[4]), "ctimeNs": str(before[5])}


def _performance_worker_environment(rustc: str, cargo: str, environment_sha: str,
                                    lock: Path, snapshot: FilePin) -> dict[str, str]:
    return {**os.environ, "KRR_PERF_RUSTC": rustc, "KRR_PERF_CARGO": cargo,
            "KRR_PERF_ENVIRONMENT_SHA256": environment_sha, "KRR_PERF_LOCK_PATH": str(lock),
            "KRR_PERF_SOURCE_SNAPSHOT_PATH": snapshot["path"]}
