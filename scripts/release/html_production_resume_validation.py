from __future__ import annotations

from collections.abc import Mapping, Sequence
from pathlib import Path
from typing import cast

import html_performance_reference as reference
import verify_html_performance_evidence as gate
from html_production_arm_pins import _same_arm_identity
from html_production_epoch_resume import _validate_epoch_resume_contexts
from html_production_execution_inputs import _validate_planned_executable
from html_production_pins import FilePin
from html_production_provenance_types import (
    ArmPin,
    ContextSnapshot,
    EpochContextSnapshot,
)


def _validate_resume_batch(
    receipt: Mapping[str, object],
    bundle: gate.Bundle,
    attempts: Sequence[Mapping[str, FilePin]],
    *,
    head: str,
    source: gate.JsonObject,
    before_context: ContextSnapshot | EpochContextSnapshot,
    after_context: ContextSnapshot | EpochContextSnapshot,
    arms: Mapping[str, ArmPin],
    epoch_root: Path | None = None,
    epoch_log_directory: Path | None = None,
    reference_proof: reference.ReferenceParentProof | None = None,
    git_query: gate.GitQuery | None = None,
) -> None:
    if before_context.get("schema") == "krr-html-performance-context-epoch-v3":
        gate.require(epoch_root is not None and epoch_log_directory is not None,
                     "resume epoch validation context is missing")
        if epoch_root is None or epoch_log_directory is None:
            raise ValueError("resume epoch validation context is missing")
        _validate_epoch_resume_contexts(bundle, receipt, epoch_root, head, source,
                                        before_context, after_context, epoch_log_directory, arms,
                                        git_query=git_query)
    else:
        _validate_legacy_resume_contexts(receipt, bundle, head, source, before_context, after_context)
    for attempt in attempts:
        expected = bundle.json(attempt["expected"])
        old_arms = gate._object(expected.get("arms"), "resume expected arms")
        baseline_id = gate.baseline_arm_id(expected)
        gate.require(all(_same_arm_identity(gate._object(old_arms.get(raw_arm), "resume arm"),
                                            gate._object(arms.get(raw_arm), "current arm"))
                         for raw_arm in (baseline_id, "candidate")),
                     "resume build pins differ")
        if before_context.get("schema") == "krr-html-performance-context-epoch-v3":
            _validate_resume_worker_roles(bundle, receipt, expected, arms,
                                          cast(gate.JsonObject, before_context), reference_proof)


def _validate_resume_worker_roles(
    bundle: gate.Bundle, receipt: Mapping[str, object], expected: gate.JsonObject,
    arms: Mapping[str, ArmPin], context_value: gate.JsonObject,
    reference_proof: reference.ReferenceParentProof | None,
) -> None:
    artifacts = gate._object(receipt.get("buildArtifacts"), "resume build artifacts")
    workers = gate._object(context_value.get("systemWorkers"), "resume workers")
    old_arms = gate._object(expected.get("arms"), "resume expected arms")
    for role, arm_id in (("baseline", gate.baseline_arm_id(expected)), ("candidate", "candidate")):
        arm = gate._object(old_arms.get(arm_id), "resume expected arm")
        artifact = gate._object(artifacts.get(role), "resume build artifact")
        gate.require(_same_arm_identity(arm, gate._object(arms.get(arm_id), "current arm")),
                     "resume build pins differ")
        gate.require(arm.get("build_artifact_ref") == artifact
                     and gate._object(arms.get(arm_id), "current arm").get("build_artifact_ref") == artifact,
                     "resume role artifact differs")
        proof = bundle.json(artifact)
        frozen = gate._object(proof.get("frozenBinary"), "resume frozen binary")
        worker = gate._object(gate._object(workers.get(role), "resume worker observation").get("worker"),
                              "resume worker pin")
        physical = bundle.file(frozen)
        gate.require(worker.get("sha256") == frozen.get("sha256") == arm.get("binary_sha256"),
                     "resume worker role differs")
        if role == "baseline" and reference_proof is not None and reference_proof.transport_sources:
            _validate_planned_executable(proof, worker, reference_proof=reference_proof)
            bundle.file(worker)
        else:
            gate.require(worker.get("path") in (frozen.get("path"), str(physical)),
                         "resume worker role differs")
        if role == "candidate":
            origin = gate._object(context_value.get("epochOrigin"), "resume epoch origin")
            gate.require(artifact == origin.get("artifact") and worker == frozen,
                         "resume candidate origin differs")


def _validate_legacy_resume_contexts(
    receipt: Mapping[str, object], bundle: gate.Bundle, head: str, source: gate.JsonObject,
    before_context: Mapping[str, object], after_context: Mapping[str, object],
) -> None:
    gate.require(receipt.get("head") == head, "resume batch HEAD differs")
    source_refs = gate._object(receipt.get("source"), "resume source refs")
    context_refs = gate._object(receipt.get("contexts"), "resume context refs")
    gate.require(bundle.json(source_refs["before"]) == source,
                 "resume source-before differs")
    gate.require(bundle.json(context_refs["before"]) == before_context,
                 "resume context-before differs")
    gate.require(bundle.json(context_refs["end"]) == after_context,
                 "resume context-end differs")
