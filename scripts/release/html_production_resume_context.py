from __future__ import annotations

import re
from collections.abc import Mapping
from pathlib import Path

import html_performance_remote_evidence as remote_evidence
import verify_html_performance_evidence as gate
from html_production_pins import FilePin, _pinned_file
from html_production_provenance_types import FixedEpochContextInput
from html_production_receipts import (
    BATCH_RECEIPT_SCHEMA_V2,
    BATCH_RECEIPT_SCHEMA_V3,
    _receipt_file_pin,
)


def _resume_condition_plan(
    bundle: gate.Bundle, receipt: Mapping[str, object], condition_id: str,
    expected_plan: gate.JsonObject,
) -> tuple[Path, gate.JsonObject, FilePin]:
    label = re.sub(r"[^a-zA-Z0-9.-]+", "_", condition_id)
    contexts = gate._object(receipt.get("contexts"), "resume context refs")
    context_before = bundle.json(contexts["before"])
    inputs = gate._objects(context_before.get("inputs"), "resume context inputs")
    matches = [row for row in inputs
               if Path(gate._text(row.get("path"), "resume plan path")).parts[-3:]
               == ("conditions", label, "operation-plan.json")]
    gate.require(len(matches) == 1, "resume condition plan is ambiguous or missing")
    row = matches[0]
    gate.require(row.get("exists") is True, "resume condition plan is unavailable")
    pin = _receipt_file_pin(row, "resume condition plan")
    gate.require(pin["path"] in bundle.files, "resume condition plan is absent from bundle")
    plan = bundle.json(pin)
    gate.require(plan.get("conditionId") == condition_id and plan == expected_plan,
                 "resume condition plan differs from current declared plan")
    return Path(pin["path"]), plan, pin


def _resume_context_pin(
    bundle: gate.Bundle, receipt: Mapping[str, object], current: FilePin, previous_pin: FilePin,
) -> FilePin:
    contexts = gate._object(receipt.get("contexts"), "resume context refs")
    previous = bundle.json(contexts["before"])
    rows = gate._objects(previous.get("inputs"), "resumed context inputs")
    matches = [row for row in rows if gate._text(row.get("path"),
               "resumed context input path") == previous_pin["path"]]
    gate.require(len(matches) == 1, "resume context input is ambiguous or missing")
    row = matches[0]
    pin: FilePin = {"path": gate._text(row.get("path"), "resume snapshot path"),
                    "sha256": gate._text(row.get("sha256"), "resume snapshot SHA")}
    gate.require(row.get("exists") is True and pin == previous_pin
                 and pin["sha256"] == current["sha256"],
                 "resume context input differs")
    _pinned_file(Path(current["path"]), current["sha256"])
    _pinned_file(Path(pin["path"]), pin["sha256"])
    bundle.file(pin)
    return pin


def _resume_candidate_build_proof(bundle: gate.Bundle, receipt: Mapping[str, object]) -> gate.JsonObject:
    artifacts = gate._object(receipt.get("buildArtifacts"), "resume build artifacts")
    artifact = _receipt_file_pin(artifacts.get("candidate"), "resume candidate build artifact")
    return bundle.json(artifact)


def _resume_candidate_snapshot_pin(bundle: gate.Bundle, receipt: Mapping[str, object]) -> FilePin:
    proof = _resume_candidate_build_proof(bundle, receipt)
    return _receipt_file_pin(proof.get("sourceSnapshotRef"), "resume candidate source snapshot")


def _resume_legacy_source_before(bundle: gate.Bundle, receipt: Mapping[str, object],
                                 initial: gate.JsonObject) -> FilePin:
    proof = _resume_candidate_build_proof(bundle, receipt)
    source = _receipt_file_pin(proof.get("sourceBeforeRef"), "resume candidate source before")
    endpoints = gate._object(receipt.get("source"), "resume source refs")
    endpoint = _receipt_file_pin(endpoints.get("before"), "resume source before")
    gate.require(endpoint["sha256"] == source["sha256"] and bundle.json(source) == initial,
                 "resume candidate source before differs")
    bundle.file(endpoint)
    _pinned_file(Path(source["path"]), source["sha256"])
    return source


def _resume_fixed_source_pins(
    root: Path, bundle: gate.Bundle, receipt: Mapping[str, object],
    origin: FixedEpochContextInput, *, git_query: gate.GitQuery | None = None,
) -> tuple[FilePin, FilePin]:
    """Select only the original authenticated SDK source; do not certify the live checkout."""
    fixed = remote_evidence.validate_fixed_epoch_candidate_origin(
        origin["directory"], root, origin["manifest_sha256"], origin["artifact_path"],
        origin["artifact_sha256"], origin["head"], git_query=git_query,
    )
    origin_bundle = gate.Bundle(origin["directory"])
    artifact = origin_bundle.relative_reference(origin["artifact_path"], origin["artifact_sha256"])
    artifacts = gate._object(receipt.get("buildArtifacts"), "resume build artifacts")
    gate.require(_receipt_file_pin(artifacts.get("candidate"), "resume candidate artifact") == artifact
                 and receipt.get("head") == fixed.head, "resume fixed origin identity differs")
    proof = origin_bundle.json(artifact)
    fixed_source = _receipt_file_pin(proof.get("sourceBeforeRef"), "fixed source")
    fixed_snapshot = _receipt_file_pin(proof.get("sourceSnapshotRef"), "fixed snapshot")
    receipt_source = gate._object(receipt.get("source"), "resume source")
    gate.require(_receipt_file_pin(receipt_source.get("before"), "resume source before") == fixed_source
                 and _resume_candidate_snapshot_pin(bundle, receipt) == fixed_snapshot
                 and fixed_snapshot["sha256"] == fixed.snapshot_sha256
                 and proof.get("frozenBinary") == origin["workers"].get("candidate")
                 and gate._object(proof.get("frozenBinary"), "fixed binary").get("sha256")
                 == fixed.binary_sha256,
                 "resume fixed source identity differs")
    origin_bundle.file(fixed_source)
    origin_bundle.file(fixed_snapshot)
    bundle.file(fixed_source)
    gate.require(gate.sha256(root / gate.HARNESS_ROOT / "Cargo.lock") == fixed.lock_sha256,
                 "resume fixed lock differs")
    snapshot = _resume_context_pin(bundle, receipt, fixed_snapshot, fixed_snapshot)
    return fixed_source, snapshot


def _resume_catalog_validation_pin(bundle: gate.Bundle, receipt: Mapping[str, object],
                                   empty_path: Path | None = None) -> FilePin:
    attempts = gate._objects(receipt.get("attempts"), "resume attempts")
    declared = receipt.get("catalogCaptureValidationRef")
    if receipt.get("schema") in (BATCH_RECEIPT_SCHEMA_V2, BATCH_RECEIPT_SCHEMA_V3):
        pin = _receipt_file_pin(declared, "resume catalog validation")
        bundle.file(pin)
        for attempt in attempts:
            expected = bundle.json(attempt["expected"])
            gate.require(_receipt_file_pin(expected.get("catalogCaptureValidationRef"),
                                           "resume catalog validation") == pin,
                         "resume catalog validation declarations differ")
        return pin
    gate.require(declared is None, "unexpected catalog validation declaration")
    if not attempts:
        gate.require(empty_path is not None, "resume catalog validation declaration is missing")
        contexts = gate._object(receipt.get("contexts"), "resume context refs")
        rows = gate._objects(bundle.json(contexts["before"]).get("inputs"), "resume context inputs")
        matches = [row for row in rows if row.get("path") == str(empty_path)]
        gate.require(len(matches) == 1 and matches[0].get("exists") is True,
                     "resume catalog validation declaration is missing or ambiguous")
        pin = _receipt_file_pin(matches[0], "resume catalog validation")
        bundle.file(pin)
        return pin
    pins = [
        _receipt_file_pin(bundle.json(attempt["expected"]).get("catalogCaptureValidationRef"),
                          "resume catalog validation")
        for attempt in attempts
    ]
    gate.require(all(pin == pins[0] for pin in pins),
                 "resume catalog validation declarations differ")
    return pins[0]
