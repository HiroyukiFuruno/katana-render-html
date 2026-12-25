from __future__ import annotations

from collections.abc import Mapping
from pathlib import Path
from typing import TypedDict

import verify_html_performance_evidence as gate
from html_production_pins import FilePin


class Provenance(TypedDict):
    rustc: str
    cargo: str
    environment_sha256: str


class ArmPin(TypedDict):
    binary_sha256: str
    source_snapshot_sha256: str
    lock_sha256: str
    build_artifact_ref: FilePin


class ToolContext(TypedDict):
    rustc: str
    cargo: str
    platform: str
    cpuCount: int | None
    environmentSha256: str


class ContextSnapshot(TypedDict):
    source: gate.JsonObject
    inputs: list[gate.JsonObject]
    registry: gate.JsonObject
    cache: gate.JsonObject
    cacheUnion: dict[str, gate.JsonObject]
    scope: dict[str, str]
    config: list[gate.JsonObject]
    preference: gate.JsonObject
    toolContext: ToolContext


class FixedEpochContextInput(TypedDict):
    directory: Path
    manifest_sha256: str
    artifact_path: str
    artifact_sha256: str
    head: str
    workers: Mapping[str, gate.JsonObject]


class EpochContextSnapshot(TypedDict):
    schema: str
    epochOrigin: gate.JsonObject
    liveCheckout: gate.JsonObject
    systemWorkers: gate.JsonObject
    workerEnvironment: gate.JsonObject
    inputs: list[gate.JsonObject]
    registry: gate.JsonObject
    cache: gate.JsonObject
    cacheUnion: dict[str, gate.JsonObject]
    scope: dict[str, str]
    config: list[gate.JsonObject]
    preference: gate.JsonObject
    toolContext: ToolContext
