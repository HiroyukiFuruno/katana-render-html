from __future__ import annotations

from pathlib import Path
from typing import cast

import verify_html_performance_evidence as gate
from html_production_arm_pins import expected_arm_pins
from html_production_condition_inputs import _condition_provenance
from html_production_execution_inputs import _validate_planned_executable
from html_production_pins import FilePin, SizedFilePin, _pinned_json
from html_production_preflight import _preflight_planned_transport
from html_production_preparation_contract import (
    ConditionPlan,
    MeasurementInputs,
    PreparedRun,
    VerifiedBuilds,
)
from html_production_resume_builds import _validate_empty_resume_builds
from html_production_resume_validation import _validate_resume_worker_roles


def authenticate_inputs(
    setup: PreparedRun, artifacts: VerifiedBuilds, catalog: ConditionPlan,
) -> MeasurementInputs:
    all_measurement_rows = catalog.all_measurement_rows
    binaries = artifacts.binaries
    binding = setup.baseline.binding
    build_artifact_refs = artifacts.build_artifact_refs
    build_inputs = setup.workspace.build_inputs
    build_pins = artifacts.build_pins
    builds = artifacts.builds
    capacity_configs = artifacts.capacity_configs
    catalog_binary_refs = setup.selection.catalog_binary_refs
    catalog_capture_validation_pin = setup.baseline.catalog_capture_validation_pin
    catalog_conditions = setup.selection.catalog_conditions
    catalog_manifest_path = setup.request.catalog_manifest_path
    catalog_manifest_pin = setup.selection.catalog_manifest_pin
    catalog_plan_pin = setup.selection.catalog_plan_pin
    condition_transport_refs = catalog.condition_transport_refs
    fixed_epoch = setup.request.fixed_epoch
    fresh_inputs = setup.workspace.fresh_inputs
    fresh_reference = setup.baseline.fresh_reference
    git_query = setup.selection.git_query
    lock = setup.baseline.lock
    origin_artifact = setup.snapshot.origin_artifact
    origin_bundle = setup.snapshot.origin_bundle
    owner_lock = setup.baseline.owner_lock
    reference_contract = setup.baseline.reference_contract
    reference_proof = setup.baseline.reference_proof
    reference_transport_refs = setup.baseline.reference_transport_refs
    reference_wrapper_pin = setup.baseline.reference_wrapper_pin
    resumed_attempts = setup.selection.resumed_attempts
    resumed_bundle = setup.selection.resumed_bundle
    resumed_receipt = setup.selection.resumed_receipt
    root = setup.request.root
    font_probe_input_paths: list[Path] = []
    if catalog_conditions:
        first_catalog = catalog_conditions[0]
        font_probe_input_paths = [
            Path(first_catalog["font_identity_request"]["path"]),
            Path(first_catalog["font_identity_response"]["path"]),
            Path(first_catalog["font_identity_binary_path"]),
        ]
    provenance_input_paths = [
        Path(cast(str, ref["path"]))
        for row in all_measurement_rows if row["catalog"]
        for ref in _condition_provenance(row, resumed_bundle)
    ]
    input_paths = [*[cast(Path, row["fixture"]) for row in all_measurement_rows],
                   *[cast(Path, row["plan_path"]) for row in all_measurement_rows],
                   *[cast(Path, row["dom"]) for row in all_measurement_rows if row["dom"] is not None],
                   *[Path(cast(FilePin, row["operation_evidence"])["path"]) for row in all_measurement_rows if row["catalog"]],
                   *[Path(cast(FilePin, row["capture"])["path"]) for row in all_measurement_rows if row["catalog"]],
                   *[Path(pin["path"]) for row in all_measurement_rows if row["catalog"]
                     for pin in cast(list[FilePin], row["link_captures"])],
                   *[Path(cast(SizedFilePin, row["chrome_capture"])['path']) for row in all_measurement_rows if row["catalog"]],
                   *[Path(cast(SizedFilePin, row["chrome_receipt"])['path']) for row in all_measurement_rows if row["catalog"]],
                   *font_probe_input_paths,
                   *provenance_input_paths,
                   *([catalog_manifest_path] if catalog_manifest_path is not None else []),
                   *([Path(catalog_plan_pin["path"])] if catalog_plan_pin is not None else []),
                   *([Path(catalog_capture_validation_pin["path"])] if catalog_capture_validation_pin is not None else []),
                   *([Path(pin["path"]) for pin in (
                       catalog_binary_refs.proof_ref,
                       catalog_binary_refs.build_report_ref,
                       catalog_binary_refs.binary_ref,
                       catalog_binary_refs.current_build_report_ref,
                   )] if catalog_binary_refs is not None else []),
                   lock, Path(build_inputs.snapshot["path"]), *binaries.values(),
                   *[dict(reference_proof.transport_sources).get(pin["path"], Path(pin["path"]))
                     if reference_proof is not None else Path(pin["path"])
                     for pin in reference_transport_refs],
                   binding.document, binding.state, binding.registry, *capacity_configs,
                   *[Path(pin["path"]) for pin in build_pins]]
    input_paths = list(dict.fromkeys(input_paths))
    if resumed_bundle is not None and resumed_receipt is not None:
        context_refs = gate._object(resumed_receipt.get("contexts"), "resume context refs")
        old_context = resumed_bundle.json(context_refs["before"])
        input_paths = [
            Path(gate._text(item.get("path"), "resumed context input path"))
            for item in gate._objects(old_context.get("inputs"), "resumed context inputs")
        ]
    arms = expected_arm_pins(
        builds, build_inputs.snapshot["sha256"], build_artifact_refs,
        reference_parent=reference_proof, reference_contract=reference_contract,
        fresh_snapshot_sha256=fresh_inputs.snapshot["sha256"] if fresh_inputs is not None else None,
        fresh_lock_sha256=fresh_reference.build_pins["lockSha256"] if fresh_reference is not None else None,
    )
    binary_refs: dict[str, gate.JsonObject] = {
        role: {"path": str(build.binary), "sha256": build.binary_sha256}
        for role, build in builds.items()
    }
    for role, artifact in build_artifact_refs.items():
        proof = _pinned_json(Path(artifact["path"]), artifact["sha256"])
        _validate_planned_executable(proof, binary_refs[role],
                                     reference_proof=reference_proof if role == "baseline" else None)
    if fixed_epoch is not None and resumed_bundle is not None and resumed_receipt is not None:
        previous_contexts = gate._object(resumed_receipt.get("contexts"), "resume context refs")
        previous_context = resumed_bundle.json(previous_contexts["before"])
        for attempt in resumed_attempts:
            _validate_resume_worker_roles(resumed_bundle, resumed_receipt,
                                          resumed_bundle.json(attempt["expected"]), arms,
                                          previous_context, reference_proof)
    catalog_refs: dict[str, object] = {}
    if catalog_conditions is not None:
        if catalog_binary_refs is None:
            raise ValueError("catalog binary proof refs are missing")
        catalog_refs = {"catalogManifestRef": catalog_manifest_pin, "catalogPlanRef": catalog_plan_pin,
                        "catalogCaptureValidationRef": catalog_capture_validation_pin,
                        "catalogBinaryProofRef": catalog_binary_refs.proof_ref,
                        "catalogBuildReportRef": catalog_binary_refs.build_report_ref,
                        "catalogCaptureBinaryRef": catalog_binary_refs.binary_ref,
                        "catalogCurrentBuildReportRef": catalog_binary_refs.current_build_report_ref}
    transport_bundles = [bundle for bundle in (resumed_bundle, origin_bundle) if bundle is not None]
    reference_sources = dict(reference_proof.transport_sources) if reference_proof is not None else {}
    preflight_transport_refs = _preflight_planned_transport(
        root, all_measurement_rows, cast(gate.JsonObject, build_inputs.snapshot), arms, binary_refs,
        reference_contract, catalog_refs, condition_transport_refs,
        transport_bundles, reference_sources, resumed_bundle, owner_lock,
    )
    if resumed_bundle is not None and resumed_receipt is not None and not resumed_attempts:
        if fixed_epoch is None:
            _validate_empty_resume_builds(resumed_bundle, root, resumed_receipt, arms,
                                          reference_contract, git_query=git_query)
        else:
            gate.require(reference_proof is not None and reference_wrapper_pin is not None,
                         "empty fixed epoch requires verified historical baseline")
            artifacts = gate._object(resumed_receipt.get("buildArtifacts"), "empty epoch artifacts")
            gate.require(artifacts.get("baseline") == reference_wrapper_pin
                         and artifacts.get("candidate") == origin_artifact,
                         "empty epoch build roles differ")
    return MeasurementInputs(
        input_paths=input_paths, arms=arms, binary_refs=binary_refs,
        transport_bundles=transport_bundles, reference_sources=reference_sources,
        preflight_transport_refs=preflight_transport_refs,
    )
