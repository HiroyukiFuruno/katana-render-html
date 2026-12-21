from __future__ import annotations

from pathlib import Path

import verify_html_performance_evidence as gate
from html_production_catalog_capture import validate_interaction
from html_production_catalog_types import OperationPlan
from html_production_encoding import write
from html_production_pins import FilePin
from html_production_preparation_contract import BuildWorkspace
from html_production_receipts import _receipt_file_pin
from html_production_reference_inputs import (
    create_fresh_reference_inputs,
    resume_fresh_reference_inputs,
)
from html_production_resume_context import (
    _resume_candidate_snapshot_pin,
    _resume_context_pin,
)
from html_production_run_contract import (
    BatchSelection,
    ProductionRequest,
    ReferenceSelection,
    SourceSnapshot,
)
from html_production_source import (
    BuildSourceInputs,
    FreshReferenceInputs,
    write_build_source_inputs,
)


def prepare_workspace(
    request: ProductionRequest, selection: BatchSelection, snapshot: SourceSnapshot,
    baseline: ReferenceSelection,
) -> BuildWorkspace:
    binding = baseline.binding
    catalog_conditions = selection.catalog_conditions
    catalog_manifest_path = request.catalog_manifest_path
    catalog_manifest_pin = selection.catalog_manifest_pin
    catalog_plan_pin = selection.catalog_plan_pin
    fixed_epoch = request.fixed_epoch
    fixed_reference = request.fixed_reference
    fresh_reference = baseline.fresh_reference
    git_query = selection.git_query
    initial = snapshot.initial
    origin_artifact = snapshot.origin_artifact
    origin_bundle = snapshot.origin_bundle
    output = request.output
    reference_head = selection.reference_head
    resumed_attempts = selection.resumed_attempts
    resumed_bundle = selection.resumed_bundle
    resumed_receipt = selection.resumed_receipt
    root = request.root
    fixture: Path | None = None
    dom: Path | None = None
    plan: OperationPlan | None = None
    plan_path: Path | None = None
    plan_pin: FilePin | None = None
    if catalog_conditions is None:
        fixture = root / "tests/fixtures/html/interaction-fidelity.html"
        dom = root / "tmp/html-interaction-suite/krr.json"
        state = gate.read_json(dom)
        validate_interaction(state, gate.sha256(fixture))
        plan = {"fixture_sha256": gate.sha256(fixture), "operation": "action-button-toggle", "x": 100.0, "y": 100.0, "expected_dom_state_path": str(dom), "expected_dom_state_sha256": gate.sha256(dom)}
        plan_path = output / "operation-plan.json"
        plan_pin = write(plan_path, plan)
    extra_capacity_inputs: dict[str, FilePin] = {}
    if catalog_manifest_pin is not None:
        extra_capacity_inputs["catalogManifestRef"] = catalog_manifest_pin
    if catalog_plan_pin is not None:
        extra_capacity_inputs["catalogPlanRef"] = catalog_plan_pin
    fixed_resume = ((resumed_bundle, resumed_receipt, fixed_epoch)
                    if resumed_bundle is not None and resumed_receipt is not None
                    and fixed_epoch is not None else None)
    if fixed_epoch is not None and resumed_receipt is None:
        if origin_bundle is None or origin_artifact is None:
            raise ValueError("fixed epoch origin is missing")
        origin_proof = origin_bundle.json(origin_artifact)
        fixed_source = _receipt_file_pin(origin_proof.get("sourceBeforeRef"), "fixed source")
        fixed_snapshot = _receipt_file_pin(origin_proof.get("sourceSnapshotRef"), "fixed snapshot")
        fixed_capacity = _receipt_file_pin(origin_proof.get("capacityInputRef"), "fixed capacity input")
        for pin in (fixed_source, fixed_snapshot, fixed_capacity):
            origin_bundle.file(pin)
        build_inputs = BuildSourceInputs(
            fixed_source, fixed_capacity, fixed_snapshot,
            gate.committed_records(root, fixed_epoch["head"], git_query=git_query),
        )
    else:
        legacy_resume = ((resumed_bundle, resumed_receipt)
                         if resumed_bundle is not None and resumed_receipt is not None
                         and fixed_epoch is None else None)
        build_inputs = write_build_source_inputs(root, output, initial, binding,
            git_query=git_query, extra_capacity_inputs=extra_capacity_inputs,
            fixed_resume=fixed_resume, legacy_resume=legacy_resume)
    if fixed_epoch is None and resumed_receipt is not None and resumed_bundle is not None:
        build_inputs = build_inputs._replace(snapshot=_resume_context_pin(
            resumed_bundle, resumed_receipt, build_inputs.snapshot,
            _resume_candidate_snapshot_pin(resumed_bundle, resumed_receipt),
        ))
    fresh_inputs: FreshReferenceInputs | None = None
    if fresh_reference is not None:
        fresh_inputs = (resume_fresh_reference_inputs(root, resumed_bundle, resumed_receipt,
                                                    fresh_reference, git_query=git_query)
                        if resumed_bundle is not None and resumed_receipt is not None else
                        create_fresh_reference_inputs(root, output, fresh_reference,
                                                      build_inputs.source_before, git_query=git_query))
    approved = write(output / "approved-source.json", initial)
    head = gate._text(initial["head"], "source HEAD")
    if fixed_reference:
        gate.require(head == reference_head, "candidate HEAD changed after reference environment admission")
    if resumed_bundle is not None:
        gate.require(all((resumed_bundle.json(attempt["expected"]).get("fixedReferenceRef") is not None)
                         == fixed_reference for attempt in resumed_attempts), "resume comparison mode differs")
    inventory_digest = gate._text(initial["inventoryDigest"], "source inventory digest")
    target = root / "target"
    source_records = build_inputs.source_records
    if catalog_manifest_path is not None:
        manifest_value = gate.read_json(catalog_manifest_path)
        feature_catalog_path = Path(gate._text(manifest_value.get("catalogPath"), "feature catalog path"))
        feature_catalog_sha = gate._text(manifest_value.get("catalogSha256"), "feature catalog SHA")
        feature_relative = feature_catalog_path.relative_to(root).as_posix()
        gate.require(source_records.get(feature_relative, (None,))[0] == feature_catalog_sha,
                     "catalog feature source differs from current committed HEAD")
        for condition in catalog_conditions or []:
            fixture_relative = condition["fixture"].relative_to(root).as_posix()
            gate.require(source_records.get(fixture_relative, (None,))[0] == condition["fixture_sha256"],
                         f"catalog fixture differs from current committed HEAD: {fixture_relative}")
    return BuildWorkspace(
        fixture=fixture, dom=dom, plan=plan, plan_path=plan_path, plan_pin=plan_pin,
        build_inputs=build_inputs, fresh_inputs=fresh_inputs, approved=approved, head=head,
        inventory_digest=inventory_digest, target=target, source_records=source_records,
    )
