from __future__ import annotations

import os
from collections.abc import Mapping, Sequence
from pathlib import Path

import html_performance_reference as reference
import verify_html_performance_evidence as gate
from html_production_build_types import ArmBuildResult
from html_production_execution_inputs import _validate_planned_executable
from html_production_pins import FilePin
from html_production_provenance_types import ArmPin
from html_production_receipts import _receipt_file_pin


def _resume_builds(
    bundle: gate.Bundle, receipt: Mapping[str, object], attempts: Sequence[Mapping[str, FilePin]],
    *, reference_proof: reference.ReferenceParentProof | None = None,
) -> tuple[dict[str, ArmBuildResult], dict[str, FilePin], list[FilePin]]:
    expected = bundle.json(attempts[0]["expected"]) if attempts else None
    arms = gate._object(expected.get("arms"), "resume expected arms") if expected else None
    baseline = gate.baseline_arm_id(expected) if expected else gate.DEFAULT_BASELINE_ARM_ID
    artifacts = gate._object(receipt.get("buildArtifacts"), "resume build artifacts")
    builds: dict[str, ArmBuildResult] = {}
    artifact_pins: dict[str, FilePin] = {}
    for role, raw_arm in (("baseline", baseline), ("candidate", "candidate")):
        artifact = _receipt_file_pin(artifacts.get(role), "resume build artifact")
        arm = gate._object(arms.get(raw_arm), "resume expected arm") if arms else None
        if arm is not None:
            gate.require(arm.get("build_artifact_ref") == artifact, "resume build role proof differs")
        proof = bundle.json(artifact)
        binary: FilePin
        if role == "baseline" and reference_proof is not None and reference_proof.transport_sources:
            binary = {"path": str(reference_proof.frozen_binary_path), "sha256": reference_proof.binary_sha256}
            _validate_planned_executable(proof, dict(binary), reference_proof=reference_proof)
            bundle.file(proof.get("frozenBinary"))
            bundle.file(binary)
        else:
            binary = _receipt_file_pin(proof.get("frozenBinary"), "resume frozen binary")
            bundle.file(binary)
        gate.require((arm is None or binary["sha256"] == arm.get("binary_sha256"))
                     and os.access(binary["path"], os.X_OK), "resume frozen binary differs")
        builds[role] = ArmBuildResult([], Path(binary["path"]), binary["sha256"], proof, [])
        artifact_pins[role] = artifact
    pins = [_receipt_file_pin(item, "resume build pin")
            for item in gate._array(receipt.get("buildPins"), "resume build pins")]
    for pin in pins:
        bundle.file(pin)
    return builds, artifact_pins, pins


def _validate_empty_resume_builds(
    bundle: gate.Bundle, root: Path, receipt: Mapping[str, object], arms: Mapping[str, ArmPin],
    reference_contract: gate.JsonObject | None, *, git_query: gate.GitQuery | None,
) -> None:
    expected: gate.JsonObject = {
        "arms": dict(arms),
        "sourcePair": {"before": gate._object(receipt.get("source"), "resume source refs")["before"]},
        "endpointRefs": {"before": gate._object(receipt.get("contexts"), "resume context refs")["before"]},
    }
    if reference_contract is not None:
        expected["referenceParent"] = reference_contract
    verified = gate.validate_expected_builds(bundle, root, expected, git_query=git_query)
    for role, arm_id in (("baseline", gate.baseline_arm_id(expected)), ("candidate", "candidate")):
        proof, arm = verified[role], arms[arm_id]
        gate.require(proof.get("binarySha256") == arm["binary_sha256"]
                     and proof.get("sourceSnapshotSha256") == arm["source_snapshot_sha256"]
                     and proof.get("lockSha256") == arm["lock_sha256"],
                     "resume verified build identity differs")
