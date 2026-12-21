from __future__ import annotations

import json

import html_performance_memory_policy as memory_policy
import verify_html_performance_evidence as gate
from html_production_acceptance import _batch_formal_acceptance, _batch_policy_accepted
from html_production_completion import _completed_batch_ids, _saved_phase_record_count
from html_production_evidence_contract import (
    AttemptManifest,
    BatchResult,
    EndContext,
    TransportBundle,
)
from html_production_failed_receipt import _finalize_with_failure_receipt
from html_production_pins import FilePin
from html_production_preparation_contract import PlannedBatch
from html_production_receipts import _attempt_condition_id, write_batch_receipt
from html_production_verification import (
    _verify_and_seal_catalog_batch,
    write_formal_verification_receipt,
)


def seal_batch(
    batch: PlannedBatch, outcome: BatchResult, closing: EndContext, records: AttemptManifest,
    package: TransportBundle,
) -> None:
    _allow_catalog_diagnostic = batch.setup.request._allow_catalog_diagnostic
    batch_failure = outcome.batch_failure
    before_pin = batch.opening.before_pin
    build_artifact_refs = batch.artifacts.build_artifact_refs
    build_inputs = batch.setup.workspace.build_inputs
    build_pins = batch.artifacts.build_pins
    bundle = package.bundle
    catalog_capture_validation_pin = batch.setup.baseline.catalog_capture_validation_pin
    catalog_manifest_path = batch.setup.request.catalog_manifest_path
    completed_rows = outcome.completed.completed_rows
    end_pin = closing.end_pin
    expected_all = outcome.completed.expected_all
    fixed_context_pin = batch.opening.fixed_context_pin
    fixed_epoch = batch.setup.request.fixed_epoch
    git_query = batch.setup.selection.git_query
    head = batch.setup.workspace.head
    host_load_skipped_ids = outcome.host_load_skipped_ids
    measurement_rows = batch.catalog.measurement_rows
    output = batch.setup.request.output
    partial_condition_pin = records.partial_condition_pin
    resumed_accepted_ids = batch.setup.selection.resumed_accepted_ids
    retention_diagnostics = outcome.completed.retention_diagnostics
    root = batch.setup.request.root
    source_end = closing.source_end
    transport_attempts = records.transport_attempts
    seal_started = False

    def seal_failed_receipt() -> FilePin:
        nonlocal seal_started
        seal_started = True
        failed_bundle = gate.Bundle(bundle)
        failed_ids = [_attempt_condition_id(failed_bundle, attempt) for attempt in transport_attempts]
        gate.require(len(failed_ids) == len(set(failed_ids)),
                     "batch attempts contain duplicate conditions")
        return write_batch_receipt(
            output, head=head, source_before=build_inputs.source_before,
            source_end=source_end, context_before=before_pin, context_end=end_pin,
            build_artifacts=build_artifact_refs, build_pins=build_pins,
            condition_ids=failed_ids, complete_condition_ids=(), policy_accepted=False,
            attempts=transport_attempts, bundle=bundle,
            catalog_validation=catalog_capture_validation_pin, epoch_context=fixed_context_pin,
        )

    def failure_seal_if_needed() -> None:
        if not seal_started:
            seal_failed_receipt()

    def finalize() -> gate.JsonObject:
        current_bundle = gate.Bundle(bundle)
        attempt_ids = [_attempt_condition_id(current_bundle, attempt)
                       for attempt in transport_attempts]
        gate.require(len(attempt_ids) == len(set(attempt_ids)),
                     "batch attempts contain duplicate conditions")
        accepted_ids = set(_completed_batch_ids(
            resumed_accepted_ids, measurement_rows, completed_rows, expected_all,
            host_load_skipped_ids=frozenset(host_load_skipped_ids),
        ))
        gate.require(accepted_ids <= set(attempt_ids), "batch complete conditions are missing from attempts")
        complete_ids = [condition_id for condition_id in attempt_ids if condition_id in accepted_ids]
        comparison_results = []
        reassessments: list[gate.JsonObject] = []
        for attempt in transport_attempts:
            result = current_bundle.json(gate._object(attempt["result"], "attempt result reference"))
            attempt_expected = current_bundle.json(gate._object(attempt["expected"], "attempt expected reference"))
            if "memoryPolicy" in result and result.get("comparisonStatus") != "fixedReference":
                paths = [current_bundle.file(pin) for pin in gate._objects(attempt_expected["reportPins"], "report pins")]
                evaluated: list[gate.JsonObject] = []
                gate._require_v2_memory_policy(
                    current_bundle, attempt_expected, result, paths,
                    non_comparable=result.get("comparisonStatus") == "nonComparable",
                    policy_version=memory_policy.CURRENT_ACCEPTANCE_POLICY_VERSION, policy_sink=evaluated,
                    assessment_sink=reassessments, allow_rejected=True,
                )
                gate.require(len(evaluated) == 1, "memory policy evaluation is missing")
                result = {**result, "memoryPolicy": evaluated[0]}
            comparison_results.append(result)
        policy_accepted = _batch_policy_accepted(batch_failure, comparison_results, True)
        paired_conditions = sum(
            result.get("comparisonStatus") == "paired" for result in comparison_results
        )
        non_comparable_conditions = sum(
            result.get("comparisonStatus") == "nonComparable" for result in comparison_results
        )
        fixed_conditions = sum(result.get("comparisonStatus") == "fixedReference" for result in comparison_results)
        summary: gate.JsonObject = {
            "head": head, "bundle": str(bundle), "checks": len(transport_attempts) * 20,
            "completeConditions": len(complete_ids), "conditions": len(attempt_ids),
            "candidateConditions": paired_conditions + non_comparable_conditions + fixed_conditions,
            "pairedConditions": paired_conditions,
            "nonComparableConditions": non_comparable_conditions,
            "formalAccepted": fixed_epoch is None and _batch_formal_acceptance(
                attempt_ids, complete_ids, policy_accepted,
            ),
            "phaseRecords": _saved_phase_record_count(comparison_results),
            "batchFailure": type(batch_failure).__name__ if batch_failure else None,
            "memoryPolicyVersion": memory_policy.CURRENT_ACCEPTANCE_POLICY_VERSION,
            "memoryPolicyAssessments": reassessments,
        }
        if retention_diagnostics:
            summary["retentionDiagnostics"] = retention_diagnostics
        if catalog_manifest_path is not None:
            def seal_batch_receipt(*, failed: bool = False) -> FilePin:
                nonlocal seal_started
                seal_started = True
                return write_batch_receipt(
                    output, head=head, source_before=build_inputs.source_before,
                    source_end=source_end, context_before=before_pin, context_end=end_pin,
                    build_artifacts=build_artifact_refs, build_pins=build_pins,
                    condition_ids=attempt_ids, complete_condition_ids=() if failed else complete_ids,
                    policy_accepted=False if failed else policy_accepted,
                    attempts=transport_attempts, bundle=bundle,
                    catalog_validation=catalog_capture_validation_pin,
                    epoch_context=fixed_context_pin,
                    partial_condition=None if failed else partial_condition_pin,
                )
            verified_result = _verify_and_seal_catalog_batch(
                bundle, root, transport_attempts, complete_ids,
                formal_ready=fixed_epoch is None and _batch_formal_acceptance(
                    attempt_ids, complete_ids, policy_accepted,
                ),
                diagnostic=_allow_catalog_diagnostic,
                batch_failure=batch_failure,
                seal=seal_batch_receipt,
                failure_seal=seal_failed_receipt,
                summary=summary,
                git_query=git_query,
                epoch_origin=fixed_epoch,
            )
            if verified_result is not None and not _allow_catalog_diagnostic:
                write_formal_verification_receipt(bundle, head, verified_result)
        return summary

    summary = _finalize_with_failure_receipt(
        finalize, failure_seal_if_needed if catalog_manifest_path is not None else None,
    )
    if catalog_manifest_path is None:
        gate._verify_legacy_diagnostic(bundle, root, git_query=git_query)
    print(json.dumps(summary))
    if batch_failure is not None:
        raise batch_failure
