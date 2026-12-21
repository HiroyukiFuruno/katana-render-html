from __future__ import annotations

from collections.abc import Callable, Sequence
from dataclasses import dataclass
from pathlib import Path

import html_performance_reference as reference
import verify_html_performance_evidence as gate
from html_production_capacity import CapacityBinding
from html_production_catalog_types import CatalogCondition
from html_production_pins import FilePin
from html_production_provenance_types import FixedEpochContextInput


@dataclass(frozen=True, slots=True)
class ProductionRequest:
    root: Path
    output: Path
    capacity_document: Path | None
    capacity_document_sha256: str | None
    catalog_manifest_path: Path | None
    _allow_legacy_diagnostic: bool
    _allow_catalog_diagnostic: bool
    max_conditions: int | None
    condition_ids: Sequence[str] | None
    resume_batch: Path | None
    reference_parent_wrapper: Path | None
    reference_parent_wrapper_sha256: str | None
    fixed_epoch: FixedEpochContextInput | None
    fixed_reference: bool


@dataclass(frozen=True, slots=True)
class BatchSelection:
    batch_mode: bool
    resumed_receipt: gate.JsonObject | None
    resumed_bundle: gate.Bundle | None
    resumed_attempts: list[dict[str, FilePin]]
    resumed_accepted_ids: list[str]
    lifecycle: Path
    git_query: gate.GitQuery
    frozen_rows: gate.JsonObject | None
    frozen_pin: FilePin | None
    reference_head: str | None
    reference_environment: gate.JsonObject | None
    catalog_conditions: list[CatalogCondition] | None
    catalog_manifest_pin: FilePin | None
    catalog_plan_pin: FilePin | None
    catalog_binary_refs: gate.CatalogBinaryRefs | None
    resumed_ids: list[str]
    resumed_id_set: set[str]
    prior_partial_pin: FilePin | None
    prior_partial: gate.JsonObject | None
    partial_condition_id: str | None
    selected_ids: list[str]
    batch_deadline: float | None


@dataclass(frozen=True, slots=True)
class SourceSnapshot:
    origin_bundle: gate.Bundle | None
    origin_artifact: FilePin | None
    fixed_source_end: FilePin | None
    initial: gate.JsonObject
    require_source_stable: Callable[[str], None]
    catalog_capture_validation: gate.JsonObject | None


@dataclass(frozen=True, slots=True)
class ReferenceSelection:
    reference_proof: reference.ReferenceParentProof | None
    reference_contract: gate.JsonObject | None
    reference_wrapper_pin: FilePin | None
    reference_transport_refs: list[FilePin]
    fresh_reference: reference.ActiveReference | None
    owner_lock: tuple[bytes, str] | None
    binding: CapacityBinding
    catalog_capture_validation_pin: FilePin | None
    harness: Path
    lock: Path
