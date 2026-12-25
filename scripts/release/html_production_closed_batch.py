from __future__ import annotations

import os
from collections.abc import Mapping
from pathlib import Path
from typing import cast

import html_performance_memory_policy as memory_policy
import verify_html_performance_evidence as gate
from html_production_closed_attempts import (
    _complete_batch_attempts,
    _reassessment_candidates,
    _validate_live_epoch_inputs,
)
from html_production_pins import FilePin
from html_production_provenance_types import FixedEpochContextInput
from html_production_receipts import (
    BATCH_RECEIPT_SCHEMA,
    BATCH_RECEIPT_SCHEMA_V2,
    BATCH_RECEIPT_SCHEMA_V3,
    _attempt_condition_id,
    _receipt_file_pin,
)
from html_production_resume_context import _resume_fixed_source_pins
from html_production_verification import _verify_completed_host_load


def load_closed_batch(
    batch: Path,
    root: Path,
    *,
    git_query: gate.GitQuery | None = None,
    current_build: gate.PartialEpochCurrentBuild | None = None,
    fixed_epoch: FixedEpochContextInput | None = None,
    memory_policy_version: str | None = None,
    accepted_condition_ids_sink: list[str] | None = None,
) -> tuple[gate.JsonObject, gate.Bundle, list[dict[str, FilePin]]]:
    receipt_path = batch / "batch-receipt.json"
    receipt = gate.read_json(receipt_path)
    schema = receipt.get("schema")
    gate.require(schema in (BATCH_RECEIPT_SCHEMA, BATCH_RECEIPT_SCHEMA_V2, BATCH_RECEIPT_SCHEMA_V3),
                 "unsupported HTML performance batch receipt")
    gate.require(("partialConditionRef" in receipt) == (schema == BATCH_RECEIPT_SCHEMA_V3),
                 "partial condition receipt field differs")
    gate.require(receipt.get("status") == "closed",
                 "HTML performance batch endpoint is not closed")
    gate.require(type(receipt.get("policyAccepted")) is bool,
                 "batch policy result is missing")
    condition_ids = [gate._text(value, "batch condition id")
                     for value in gate._array(receipt.get("conditionIds"), "batch condition ids")]
    gate.require(len(condition_ids) == len(set(condition_ids)),
                 "batch condition ids are duplicated")
    bundle_ref = _receipt_file_pin(receipt.get("bundle"), "batch bundle")
    gate.require(Path(bundle_ref["path"]) == (batch / "bundle" / "bundle.json").resolve(),
                 "batch bundle path differs")
    bundle = gate.Bundle(Path(bundle_ref["path"]).parent)
    gate.require(bundle.manifest.get("head") == receipt.get("head"),
                 "batch bundle HEAD differs")
    all_attempts = [cast(dict[str, FilePin], attempt)
                    for attempt in gate._objects(receipt.get("attempts"), "batch attempts")]
    manifest_attempts = gate._objects(bundle.manifest.get("attempts"), "bundle attempts")
    gate.require(all_attempts == manifest_attempts, "batch receipt attempts differ from bundle")
    actual_ids = [_attempt_condition_id(bundle, attempt) for attempt in all_attempts]
    gate.require(actual_ids == condition_ids, "batch condition order differs from attempts")
    complete_ids = [gate._text(value, "complete batch condition id")
                    for value in gate._array(receipt.get("completeConditionIds"),
                                             "complete batch condition ids")]
    gate.require(len(complete_ids) == len(set(complete_ids))
                 and set(complete_ids) <= set(actual_ids),
                 "batch complete condition ids are invalid")
    if schema == BATCH_RECEIPT_SCHEMA_V3:
        partial_pin = _receipt_file_pin(receipt["partialConditionRef"], "partial condition")
        partial = bundle.json(partial_pin)
        gate.require(set(partial) == {"schema", "conditionId", "expected", "pairManifest"}
                     and partial.get("schema") == "krr-html-performance-partial-condition-v1",
                     "partial condition fields differ")
        partial_id = gate._text(partial["conditionId"], "partial condition id")
        gate.require(partial_id not in set(actual_ids), "partial condition was recorded as complete")
        bundle.file(_receipt_file_pin(partial["expected"], "partial condition expected"))
        pair_manifest = bundle.json(_receipt_file_pin(partial["pairManifest"], "partial condition pairManifest"))
        if "incompletePair" in pair_manifest:
            checkpoint = gate._object(pair_manifest["incompletePair"], "incomplete worker pair")
            report = _receipt_file_pin(checkpoint.get("report"), "incomplete worker report")
            gate.require(report["path"] in bundle.files, "incomplete worker report missing from bundle")
            bundle.file(report)
    attempts = _complete_batch_attempts(bundle, all_attempts, complete_ids)
    if memory_policy_version is not None:
        attempts = _reassessment_candidates(bundle, all_attempts)
    for label in ("source", "contexts"):
        section = gate._object(receipt.get(label), "batch " + label)
        for endpoint in ("before", "end"):
            pin = _receipt_file_pin(section.get(endpoint),
                                    "batch " + label + " " + endpoint)
            bundle.file(pin)
    for arm, value in gate._object(receipt.get("buildArtifacts"), "batch build artifacts").items():
        gate.require(arm in {"baseline", "candidate"}, "unknown batch build arm")
        bundle.file(_receipt_file_pin(value, "batch " + arm + " artifact"))
    for value in gate._array(receipt.get("buildPins"), "batch build pins"):
        bundle.file(_receipt_file_pin(value, "batch build pin"))
    gate.require(current_build is None or fixed_epoch is None, "resume source modes conflict")
    if fixed_epoch is not None:
        _resume_fixed_source_pins(root, bundle, receipt, fixed_epoch, git_query=git_query)
        epoch_context = _receipt_file_pin(receipt.get("epochContextRef"), "resume epoch context")
        fixed_context = bundle.json(epoch_context)
        gate._object(fixed_context.get("programSource"), "resume program source")
        for attempt in all_attempts:
            pair = gate._object(bundle.json(attempt["expected"]).get("sourcePair"), "resume source pair")
            gate.require(pair.get("schema") == "krr-html-performance-source-epoch-v3"
                         and pair.get("epochContextRef") == epoch_context,
                         "resume epoch context differs from attempt")
    validated_builds: Mapping[str, gate.JsonObject] = {}
    shared_source: gate.SharedCurrentSource | None = None
    shared_before: gate.JsonObject | None = None
    reuse_context: object = None
    if current_build is not None:
        gate.require(bool(attempts), "partial epoch has no completed attempts")
    if attempts:
        first_expected = bundle.json(attempts[0]["expected"])
        source_refs = gate._object(receipt.get("source"), "batch source refs")
        shared_before = bundle.json(source_refs["before"])
        if fixed_epoch is not None:
            from html_performance_source_reuse import SourceReuseContext
            old_head = fixed_epoch["head"]
            records = gate.committed_records(root, old_head, git_query=git_query)
            reuse_context = SourceReuseContext(old_head, old_head, records, (), False)
        elif current_build is None:
            shared_source = gate.SharedCurrentSource(
                root, gate._text(shared_before.get("head"), "source HEAD"),
                gate.current_source(root, shared_before, git_query=git_query),
                Path(gate._text(shared_before.get("root"), "source root")),
            )
        else:
            first_pair = gate._object(first_expected.get("sourcePair"), "partial epoch source pair")
            endpoints = gate._object(first_expected.get("endpointRefs"), "partial epoch endpoints")
            receipt_contexts = gate._object(receipt.get("contexts"), "partial epoch receipt contexts")
            gate.require(shared_before == bundle.json(first_pair["before"])
                         and bundle.json(receipt_contexts["before"]) == bundle.json(endpoints["before"]),
                         "partial epoch receipt/source context differs")
            reuse_context = gate._verified_partial_epoch_source(
                bundle, root, first_expected, current_build, git_query=git_query,
            )
            _validate_live_epoch_inputs(bundle.json(endpoints["before"]), root, os.environ)
        validated_builds = gate.validate_expected_builds(
            bundle, root, first_expected, git_query=git_query, reuse_context=reuse_context,
        )
    accepted_attempts: list[dict[str, FilePin]] = []
    for attempt in attempts:
        attempt_object: gate.JsonObject = {
            key: value for key, value in attempt.items()
        }
        accepted: list[bool] = []
        gate.validate_attempt(bundle, root, attempt_object, git_query=git_query,
                             validated_builds=validated_builds, shared_source=shared_source,
                             reuse_context=reuse_context, memory_policy_version=memory_policy_version,
                             memory_acceptance_sink=accepted if memory_policy_version is not None else None,
                             allow_memory_rejected=memory_policy_version is not None)
        if memory_policy_version is None or accepted == [True]:
            accepted_attempts.append(attempt)
            if accepted_condition_ids_sink is not None:
                accepted_condition_ids_sink.append(_attempt_condition_id(bundle, attempt))
    if memory_policy_version not in memory_policy.REASSESSMENT_POLICY_VERSIONS:
        attempts = accepted_attempts
    _verify_completed_host_load(bundle, root, attempts, git_query=git_query)
    if shared_source is not None and shared_before is not None:
        gate.require(gate.current_source(root, shared_before, git_query=git_query) == shared_source.records,
                     "source changed during batch validation")
    if current_build is not None and attempts:
        first_expected = bundle.json(attempts[0]["expected"])
        endpoints = gate._object(first_expected.get("endpointRefs"), "partial epoch endpoints")
        _validate_live_epoch_inputs(bundle.json(endpoints["before"]), root, os.environ)
        gate.require(gate._verified_partial_epoch_source(
            bundle, root, first_expected, current_build, git_query=git_query,
        ) == reuse_context, "partial epoch source changed during validation")
    return receipt, bundle, attempts
