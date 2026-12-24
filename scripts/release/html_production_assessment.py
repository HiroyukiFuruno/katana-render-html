from __future__ import annotations

import json
import platform
import sys
from pathlib import Path
from typing import cast

import html_performance_memory_policy as memory_policy
import verify_html_performance_evidence as gate
from html_production_budget import _require_batch_budget
from html_production_checkpoint import write_condition_checkpoint
from html_production_completed import CompletedConditions
from html_production_contracts import ExpectedPerformance
from html_production_encoding import write
from html_production_measurement_policy import (
    _condition_measurement_policy,
    _condition_result,
)
from html_production_operation_manifest import _catalog_pair_manifest_fields
from html_production_preparation_contract import PlannedBatch
from html_production_worker_environment import _performance_worker_environment
from html_production_worker_types import ConditionWorkerCollection


def record_condition(
    *, row: gate.JsonObject, collection: ConditionWorkerCollection,
    expected: ExpectedPerformance, folder: Path,
    batch: PlannedBatch, completed: CompletedConditions, batch_deadline: float | None,
) -> BaseException | None:
    plan_data = gate._object(row["plan"], "operation plan")
    plan_path = cast(Path, row["plan_path"])
    fixture = cast(Path, row["fixture"])
    environment_sha = batch.opening.environment_sha
    order = collection.order
    reports = collection.reports
    condition_failures = collection.failures
    completed.worker_attempt_pins.extend(collection.worker_attempt_pins)
    expected["reportPins"].extend(collection.report_pins)
    actual_phase_records = collection.actual_phase_records
    measurement_policy = {} if batch.setup.request.fixed_reference else _condition_measurement_policy(
        reports, expected, condition_failures, actual_phase_records,
    )
    manifest_data: gate.JsonObject = {"measurement_executed": True, "input_sha256": expected["fixture_sha256"], "environment_sha256": environment_sha, "platform": platform.platform(), "order": order}
    if row["catalog"]:
        manifest_data.update(_catalog_pair_manifest_fields(
            plan_data, row["condition_id"], row["operation_evidence"]))
    if condition_failures:
        manifest_data.update({"measurement_status": measurement_policy["status"],
                              "failures": condition_failures})
    if batch.setup.request.fixed_reference:
        manifest_data["measurement_status"] = "fixedReference"
    manifest_pin = write(folder / "reports/pair-manifest.json", manifest_data)
    result = _condition_result(measurement_policy)
    if row["catalog"]:
        result["catalogCondition"] = expected["catalogCondition"]
        import html_performance_memory_evidence as memory_evidence
        import html_performance_retention_collection as retention_collection

        worker_environment = _performance_worker_environment(
            expected["provenance"]["rustc"], expected["provenance"]["cargo"],
            environment_sha, batch.setup.baseline.lock, batch.setup.workspace.build_inputs.snapshot,
        )
        try:
            _require_batch_budget(batch_deadline)
            retention_pin, retention_refs = retention_collection.collect(
                folder, cast(gate.JsonObject, expected), binary=batch.artifacts.binaries["candidate"],
                fixture=fixture, plan=plan_path, root=batch.setup.request.root, environment=worker_environment,
            )
            expected["memoryRetentionRef"] = retention_pin
            completed.retention_transport_pins.extend(retention_refs)
            if batch.setup.selection.frozen_rows is None:
                result["memoryPolicy"] = memory_evidence.evaluate_retention_record(
                    reports, cast(gate.JsonObject, expected), result,
                    policy_version=memory_policy.CURRENT_ACCEPTANCE_POLICY_VERSION,
                )
            else:
                from html_performance_frozen_projection import compare_candidate_reports

                retention_path = Path(retention_pin["path"])
                gate.require(gate.sha256(retention_path) == retention_pin["sha256"], "retention observation changed")
                retained = [gate._number(value, "retained RSS") for value in gate._array(
                    gate.read_json(retention_path)["retainedRssBytes"], "retained RSS samples")]
                verdict = compare_candidate_reports(batch.setup.selection.frozen_rows, plan_data, cast(gate.JsonObject, expected),
                                                    reports, retained)
                result.update(comparisonStatus="fixedReference", memoryPolicy=verdict,
                              policy={"version": verdict["version"], "policyPass": verdict["policyPass"],
                                      "phaseRecords": actual_phase_records})
        except BaseException as error:
            if not batch.setup.selection.batch_mode:
                raise
            return error
    completed.checkpoint_pins.append(write_condition_checkpoint(folder, expected, result, manifest_data))
    completed.expected_all.append((folder, expected, result, manifest_pin))
    completed.completed_rows.append(row)
    if row["catalog"] and retention_collection.needs_diagnostic(result):
        diagnostic = retention_collection.diagnose(
            folder, cast(gate.JsonObject, expected), binary=batch.artifacts.binaries["candidate"],
            fixture=fixture, plan=plan_path, root=batch.setup.request.root, environment=worker_environment,
        )
        completed.retention_diagnostics.append(diagnostic)
        print(json.dumps({"retentionDiagnostic": diagnostic}), file=sys.stderr, flush=True)
    return None
