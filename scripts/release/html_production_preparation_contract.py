from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

import html_performance_inventory as inventory_ops
import verify_html_performance_evidence as gate
from html_production_build_types import ArmBuildResult
from html_production_catalog_types import OperationPlan
from html_production_contracts import ExpectedPerformance
from html_production_pins import FilePin
from html_production_provenance_types import (
    ArmPin,
    ContextSnapshot,
    EpochContextSnapshot,
)
from html_production_run_contract import (
    BatchSelection,
    ProductionRequest,
    ReferenceSelection,
    SourceSnapshot,
)
from html_production_source import BuildSourceInputs, FreshReferenceInputs


@dataclass(frozen=True, slots=True)
class BuildWorkspace:
    fixture: Path | None
    dom: Path | None
    plan: OperationPlan | None
    plan_path: Path | None
    plan_pin: FilePin | None
    build_inputs: BuildSourceInputs
    fresh_inputs: FreshReferenceInputs | None
    approved: FilePin
    head: str
    inventory_digest: str
    target: Path
    source_records: gate.SourceRecords


@dataclass(frozen=True, slots=True)
class VerifiedBuilds:
    capacity_configs: list[Path]
    binaries: dict[str, Path]
    builds: dict[str, ArmBuildResult]
    build_artifact_refs: dict[str, FilePin]
    build_pins: list[FilePin]


@dataclass(frozen=True, slots=True)
class ConditionPlan:
    measurement_rows: list[gate.JsonObject]
    all_measurement_rows: list[gate.JsonObject]
    condition_transport_refs: list[FilePin]
    all_condition_ids: list[str]


@dataclass(frozen=True, slots=True)
class MeasurementInputs:
    input_paths: list[Path]
    arms: dict[str, ArmPin]
    binary_refs: dict[str, gate.JsonObject]
    transport_bundles: list[gate.Bundle]
    reference_sources: dict[str, Path]
    preflight_transport_refs: list[FilePin]


@dataclass(frozen=True, slots=True)
class StartContext:
    digest_cache: inventory_ops.DigestCache
    before_context: ContextSnapshot | EpochContextSnapshot
    fixed_context_pin: FilePin | None
    program_records: gate.SourceRecords
    program_head: str | None
    before_pin: FilePin
    environment_sha: str


@dataclass(frozen=True, slots=True)
class ExecutionPlan:
    planned: dict[str, ExpectedPerformance]
    planned_transport_refs: list[FilePin]


@dataclass(frozen=True, slots=True)
class PreparedRun:
    request: ProductionRequest
    selection: BatchSelection
    snapshot: SourceSnapshot
    baseline: ReferenceSelection
    workspace: BuildWorkspace


@dataclass(frozen=True, slots=True)
class PlannedBatch:
    setup: PreparedRun
    artifacts: VerifiedBuilds
    catalog: ConditionPlan
    inputs: MeasurementInputs
    opening: StartContext
    schedule: ExecutionPlan
