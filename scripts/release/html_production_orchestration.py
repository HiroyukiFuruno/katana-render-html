from __future__ import annotations

from collections.abc import Sequence
from pathlib import Path

from html_production_authenticate_inputs import authenticate_inputs
from html_production_bundle_evidence import bundle_evidence
from html_production_collect_conditions import collect_conditions
from html_production_collect_references import collect_references
from html_production_observe_end import observe_end
from html_production_observe_start import observe_start
from html_production_plan_conditions import plan_conditions
from html_production_preparation_contract import PlannedBatch, PreparedRun
from html_production_prepare_builds import prepare_builds
from html_production_prepare_workspace import prepare_workspace
from html_production_provenance_types import FixedEpochContextInput
from html_production_run_contract import ProductionRequest
from html_production_seal_batch import seal_batch
from html_production_select_conditions import select_conditions
from html_production_select_reference import select_reference
from html_production_validate_plan import validate_plan
from html_production_validate_sources import validate_sources
from html_production_write_attempts import write_attempts


def produce(root: Path, output: Path, capacity_document: Path | None = None,
            capacity_document_sha256: str | None = None,
            catalog_manifest_path: Path | None = None, *,
            _allow_legacy_diagnostic: bool = False,
            _allow_catalog_diagnostic: bool = False,
            max_conditions: int | None = None,
            condition_ids: Sequence[str] | None = None,
            resume_batch: Path | None = None,
            reference_parent_wrapper: Path | None = None,
            reference_parent_wrapper_sha256: str | None = None,
            fixed_epoch: FixedEpochContextInput | None = None,
            fixed_reference: bool = False) -> None:
    request = ProductionRequest(
        root, output, capacity_document, capacity_document_sha256, catalog_manifest_path,
        _allow_legacy_diagnostic, _allow_catalog_diagnostic, max_conditions, condition_ids,
        resume_batch, reference_parent_wrapper, reference_parent_wrapper_sha256, fixed_epoch,
        fixed_reference,
    )
    selection = select_conditions(request)
    snapshot = validate_sources(request, selection)
    baseline = select_reference(request, selection, snapshot)
    workspace = prepare_workspace(request, selection, snapshot, baseline)
    setup = PreparedRun(request, selection, snapshot, baseline, workspace)
    artifacts = prepare_builds(setup)
    catalog = plan_conditions(setup)
    inputs = authenticate_inputs(setup, artifacts, catalog)
    opening = observe_start(setup, inputs)
    schedule = validate_plan(setup, catalog, inputs, opening)
    batch = PlannedBatch(setup, artifacts, catalog, inputs, opening, schedule)
    outcome = collect_conditions(batch)
    closing = observe_end(batch)
    payload = collect_references(batch, outcome, closing)
    records = write_attempts(batch, outcome, closing, payload)
    package = bundle_evidence(batch, payload, records)
    seal_batch(batch, outcome, closing, records, package)
