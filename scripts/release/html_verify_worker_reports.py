from __future__ import annotations

import math
from pathlib import Path
from typing import cast

from html_verify_attempt_model import AttemptInputs, AttemptRecord, WorkerReports
from html_verify_baseline import baseline_arm_id, non_comparable_baseline_fragment
from html_verify_bundle import Bundle
from html_verify_execution_inputs import require_execution_binary_role
from html_verify_fields import GitQuery, JsonObject
from html_verify_git import read_json
from html_verify_guard import require
from html_verify_json_fields import _object, _objects, _text
from html_verify_noncomparable import _validate_noncomparable_baseline_order
from html_verify_numbers import _numeric
from html_verify_policy import PHASES
from html_verify_report import _validate_report
from html_verify_sample import validate_measurement_sample


def collect_reports(
    bundle: Bundle, root: Path, record: AttemptRecord, inputs: AttemptInputs,
    fixed_reference_rows: JsonObject | None, git_query: GitQuery | None,
) -> WorkerReports:
    expected, result, manifest = record.expected, record.result, record.manifest
    catalog_expected = expected.get("catalogCondition")
    before_context = record.before
    expected_arms = _object(expected["arms"], "expected arms")
    expected_baseline = baseline_arm_id(expected)
    plan, binary_refs, context_inputs = inputs
    order, pins = _objects(manifest["order"], "pair order"), _objects(expected["reportPins"], "report pins")
    fixed_reference = manifest.get("measurement_status") == "fixedReference"
    if fixed_reference:
        from html_performance_frozen_projection import (
            is_reviewed_reference_sha256,
            load_committed_reference,
            validate_measurement_environment,
        )

        reference_pin = _object(expected.get("fixedReferenceRef"), "fixed reference pin")
        require(is_reviewed_reference_sha256(reference_pin.get("sha256")), "fixed reference pin differs")
        reference_file = bundle.file(reference_pin)
        recorded_reference = read_json(reference_file)
        if recorded_reference.get("schema") == "krr-html-frozen-performance-reference-v2":
            validate_measurement_environment(recorded_reference.get("measurementEnvironment"),
                                             _object(before_context.get("toolContext"), "candidate measurement environment"))
        if fixed_reference_rows is None:
            fixed_reference_rows = load_committed_reference(root, _text(bundle.manifest.get("head"), "bundle HEAD"),
                                                            transported=reference_file, git_query=git_query)
    require(fixed_reference == (fixed_reference_rows is not None), "fixed reference admission differs")
    require(len(order) == len(pins) == (5 if fixed_reference else 10), "worker report count differs")
    non_comparable_fragment = non_comparable_baseline_fragment(expected)
    is_non_comparable = manifest.get("measurement_status") == "nonComparable"
    non_comparable_failure: JsonObject | None = None
    if is_non_comparable:
        non_comparable_condition = _object(catalog_expected, "non-comparable catalog condition")
        require(non_comparable_fragment is not None
                and result.get("comparisonStatus") == "nonComparable",
                "non-comparable measurement is not an approved baseline condition")
        failures = _objects(manifest.get("failures"), "non-comparable failures")
        require(len(failures) == 5, "non-comparable condition must retain five baseline slots")
        non_comparable_failure = failures[0]
        require(non_comparable_failure.get("status") == "nonComparable"
                and non_comparable_failure.get("conditionId") == non_comparable_condition["condition_id"]
                and non_comparable_failure.get("fragment") == non_comparable_fragment,
                "non-comparable failure does not match its catalog condition")
    else:
        require(result.get("comparisonStatus") == ("fixedReference" if fixed_reference else "paired"),
                "measurement comparison status is missing")
    paths = []
    candidate_reports: list[JsonObject] = []
    for index in range(len(order)):
        row, pin = order[index], pins[index]
        pair = index if fixed_reference else index // 2
        arm = ("candidate" if fixed_reference else
               ("baseline", "candidate")[index % 2] if pair % 2 == 0 else ("candidate", "baseline")[index % 2])
        raw_arm = expected_baseline if arm == "baseline" else arm
        binary_sha = _object(expected_arms[raw_arm], "expected arm")["binary_sha256"]
        require(row["arm"] == arm and type(row["pair_index"]) is int and row["pair_index"] == pair and row["executable_sha256"] == binary_sha, "pair order/binary differs")
        require_execution_binary_role(row, binary_refs[arm])
        bundle.file({"path": row["executable"], "sha256": binary_sha})
        binary_context = context_inputs[_text(row["executable"], "executable path")]
        require(binary_context["exists"] is True and binary_context["sha256"] == binary_sha, "binary context proof differs")
        require(row["output"] == pin["path"] and Path(_text(pin["path"], "report path")).name == f"{arm}-{pair}.json", "report path/order differs")
        path = bundle.file(pin)
        require(path.name == f"{arm}-{pair}.json", "transport must retain report basename")
        report = read_json(path)
        if is_non_comparable and arm == "baseline":
            require(non_comparable_failure is not None,
                    "non-comparable baseline failure is missing")
            _validate_noncomparable_baseline_order(
                bundle, expected, row, report, pair,
                cast(str, non_comparable_fragment), cast(JsonObject, non_comparable_failure),
            )
            continue
        require(report["measurement_executed"] is True and type(report["pair_index"]) is int and type(report["sample_count"]) is int and report["sample_count"] == 5, "actual five samples required")
        if is_non_comparable:
            arm_from_report, samples_from_report = _validate_report(report, expected)
            require(arm_from_report == "candidate" and len(samples_from_report) == 5
                    and not report.get("failure"),
                    "non-comparable candidate report must contain five samples")
            candidate_reports.append(report)
        if catalog_expected is not None:
            catalog = _object(catalog_expected, "catalog condition")
            require(report.get("condition_id") == catalog["condition_id"]
                    and report.get("case_id") == catalog["case_id"]
                    and report.get("state") == catalog["state"]
                    and report.get("operation_kind") == catalog["operation_kind"]
                    and report.get("operation_evidence_ref") == expected["operationEvidenceRef"]
                    and report.get("catalog_condition") == catalog,
                    "catalog raw performance report identity differs")
        samples = _objects(report["samples"], "report samples")
        require([s["sample"] for s in samples] == list(range(5)) and all(type(s["sample"]) is int and set(_object(s["phases"], "sample phases")) == set(PHASES) for s in samples), "incomplete sample/phase coverage")
        for sample in samples:
            validate_measurement_sample(sample, expected, plan, candidate=arm == "candidate")
        loads = _objects(row["workerLoads"], "worker loads")
        require(len(loads) == 5, "all five worker load observations required")
        for load in loads:
            require(set(load) == {"before", "after"} and all(type(load[k]) in (int, float) and math.isfinite(_numeric(load[k], "worker load")) and 0 <= _numeric(load[k], "worker load") <= 0.25 for k in ("before", "after")), "worker quiet load limit exceeded")
        require(row["load_ratio_before"] == max(_numeric(x["before"], "worker before load") for x in loads) and row["load_ratio_after"] == max(_numeric(x["after"], "worker after load") for x in loads), "worker load aggregate differs")
        for key in ("load_ratio_before", "load_ratio_after"):
            value = _numeric(row[key], "quiet load")
            require(type(value) in (int, float) and math.isfinite(value) and 0 <= value <= 0.25, "quiet load limit exceeded")
        if not is_non_comparable or arm == "candidate":
            paths.append(path)
    return WorkerReports(paths, candidate_reports, fixed_reference_rows, is_non_comparable,
                         non_comparable_failure, non_comparable_fragment)
