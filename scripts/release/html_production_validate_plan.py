from __future__ import annotations

from pathlib import Path
from typing import cast

import verify_html_performance_evidence as gate
from html_production_catalog_types import Viewport
from html_production_condition_inputs import _condition_provenance
from html_production_contracts import ExpectedPerformance
from html_production_pins import FilePin, SizedFilePin
from html_production_preflight import _planned_transport_refs, _validate_planned_inputs
from html_production_preparation_contract import (
    ConditionPlan,
    ExecutionPlan,
    MeasurementInputs,
    PreparedRun,
    StartContext,
)


def validate_plan(
    setup: PreparedRun, catalog: ConditionPlan, inputs: MeasurementInputs, opening: StartContext,
) -> ExecutionPlan:
    all_measurement_rows = catalog.all_measurement_rows
    arms = inputs.arms
    before_context = opening.before_context
    binary_refs = inputs.binary_refs
    build_inputs = setup.workspace.build_inputs
    catalog_binary_refs = setup.selection.catalog_binary_refs
    catalog_capture_validation_pin = setup.baseline.catalog_capture_validation_pin
    catalog_manifest_pin = setup.selection.catalog_manifest_pin
    catalog_plan_pin = setup.selection.catalog_plan_pin
    environment_sha = opening.environment_sha
    frozen_pin = setup.selection.frozen_pin
    frozen_rows = setup.selection.frozen_rows
    owner_lock = setup.baseline.owner_lock
    preflight_transport_refs = inputs.preflight_transport_refs
    reference_contract = setup.baseline.reference_contract
    reference_sources = inputs.reference_sources
    resumed_bundle = setup.selection.resumed_bundle
    root = setup.request.root
    transport_bundles = inputs.transport_bundles
    def planned_expected(row: gate.JsonObject) -> ExpectedPerformance:
        fixture = cast(Path, row["fixture"])
        plan_pin = cast(FilePin, gate._object(row["plan_pin"], "operation plan pin"))
        plan_data = gate._object(row["plan"], "operation plan")
        row_dom = row["dom"]
        dom_sha256 = gate._text(row["dom_sha256"], "DOM evidence SHA")
        row_viewport = gate._object(row["viewport"], "measurement viewport")
        width = gate._integer(row_viewport.get("width"), "viewport width")
        height = gate._integer(row_viewport.get("height"), "viewport height")
        operation_name = gate._text(plan_data.get("operation") if not row["catalog"]
                                    else plan_data.get("operationKind"), "operation name")
        fixture_sha256 = gate._text(row["fixture_sha256"], "fixture SHA")
        viewport_value: Viewport = {"width": width, "height": height,
                                    "scale": gate._integer(row_viewport.get("scale"), "viewport scale")}
        dom_ref: FilePin = ({"path": str(row_dom), "sha256": dom_sha256} if row_dom is not None
                           else cast(FilePin, row["operation_evidence"]))
        expected: ExpectedPerformance = {"fixture_sha256": fixture_sha256, "operation_plan_sha256": plan_pin["sha256"], "operation": operation_name, "expected_dom_state_sha256": dom_sha256, "viewport": viewport_value, "provenance": {"rustc": before_context["toolContext"]["rustc"], "cargo": before_context["toolContext"]["cargo"], "environment_sha256": environment_sha}, "arms": arms, "reportPins": [], "operationPlanRef": plan_pin, "domStateRef": dom_ref}
        if reference_contract is not None:
            expected["referenceParent"] = dict(reference_contract)
        if row["catalog"]:
            catalog_identity = {key: row[key] for key in ("condition_id", "case_id", "state", "operation_kind", "target_selector")}
            catalog_identity["fixture_path"] = str(fixture)
            expected["catalogCondition"] = {**catalog_identity, "viewport": viewport_value, "fixture_sha256": fixture_sha256}
            expected["operationEvidenceRef"] = cast(FilePin, row["operation_evidence"])
            expected["catalogManifestRef"] = cast(FilePin, catalog_manifest_pin)
            expected["catalogPlanRef"] = cast(FilePin, catalog_plan_pin)
            expected["chromeCaptureRef"] = cast(SizedFilePin, row["chrome_capture"])
            expected["chromeReceiptRef"] = cast(SizedFilePin, row["chrome_receipt"])
            expected["catalogCaptureValidationRef"] = cast(FilePin, catalog_capture_validation_pin)
            expected["fontIdentityRequestRef"] = cast(SizedFilePin, row["font_identity_request"])
            expected["fontIdentityResponseRef"] = cast(SizedFilePin, row["font_identity_response"])
            expected["fontIdentityProbeBinary"] = {
                "path": cast(str, row["font_identity_binary_path"]),
                "sha256": cast(str, row["font_identity_binary_sha256"]),
            }
            if catalog_binary_refs is None:
                raise ValueError("catalog binary proof refs are missing")
            expected["catalogBinaryProofRef"] = catalog_binary_refs.proof_ref
            expected["catalogBuildReportRef"] = catalog_binary_refs.build_report_ref
            expected["catalogCaptureBinaryRef"] = catalog_binary_refs.binary_ref
            expected["catalogCurrentBuildReportRef"] = catalog_binary_refs.current_build_report_ref
        if frozen_pin is not None:
            expected["fixedReferenceRef"] = frozen_pin
        return expected

    planned: dict[str, ExpectedPerformance] = {}
    planned_inputs: list[tuple[gate.JsonObject, gate.JsonObject, gate.JsonObject | None,
                               list[gate.JsonObject], list[gate.JsonObject], list[gate.JsonObject]]] = []
    for row in all_measurement_rows:
        expected = planned_expected(row)
        if frozen_rows is not None:
            from html_performance_frozen_projection import read_fixed_measurements

            condition_id = gate._text(row.get("condition_id"), "fixed candidate condition ID")
            frozen_condition = gate._object(frozen_rows.get(condition_id), "fixed reference condition")
            read_fixed_measurements(frozen_condition, gate._object(row["plan"], "candidate operation plan"))
        name = gate._text(row["folder_name"], "measurement folder")
        gate.require(name not in planned, "measurement folders are duplicated")
        planned[name] = expected
        provenance = _condition_provenance(row, resumed_bundle) if row["catalog"] else []
        planned_inputs.append((
            cast(gate.JsonObject, expected),
            cast(gate.JsonObject, build_inputs.snapshot),
            cast(gate.JsonObject, row["capture"]) if row["catalog"] else None,
            cast(list[gate.JsonObject], row["link_captures"]) if row["catalog"] else [],
            provenance,
            gate.planned_execution_inputs(
                root, cast(gate.JsonObject, expected), binary_refs,
                controller_lock_sha=owner_lock[1] if owner_lock is not None else None,
            ),
        ))
    _validate_planned_inputs(cast(gate.JsonObject, before_context), planned_inputs)
    planned_transport_refs = _planned_transport_refs(
        planned_inputs, preflight_transport_refs, transport_bundles, reference_sources,
    )
    gate.require(planned_transport_refs == preflight_transport_refs,
                 "planned transport closure changed after preflight")
    return ExecutionPlan(
        planned=planned, planned_transport_refs=planned_transport_refs,
    )
