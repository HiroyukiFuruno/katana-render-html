from __future__ import annotations

from collections.abc import Sequence
from pathlib import Path
from typing import cast

import verify_html_performance_evidence as gate
from html_production_contracts import ExpectedPerformance


def _condition_measurement_policy(
    reports: list[Path], expected: ExpectedPerformance,
    failures: Sequence[gate.JsonObject], actual_phase_records: int,
) -> gate.JsonObject:
    if failures:
        fragment = gate.non_comparable_baseline_fragment(expected)
        condition = expected.get("catalogCondition")
        condition_id = condition.get("condition_id") if isinstance(condition, dict) else None
        if (fragment is not None and isinstance(condition_id, str)
                and _known_fragment_failure_sequence(failures, condition_id, fragment)):
            candidate_paths = [path for path in reports if path.name.startswith("candidate-")]
            gate.require(len(candidate_paths) == 5,
                         "known non-comparable condition requires five candidate reports")
            candidate_samples = 0
            for path in candidate_paths:
                arm, samples = gate._validate_report(
                    gate.read_json(path), cast(gate.JsonObject, expected),
                )
                gate.require(arm == "candidate" and len(samples) == 5,
                             "known non-comparable candidate samples differ")
                candidate_samples += len(samples)
            gate.require(candidate_samples == 25
                         and actual_phase_records == len(gate.PHASES) * candidate_samples,
                         "known non-comparable candidate requires 25 complete samples")
            return {"status": "nonComparable", "policyPass": False,
                    "reason": "known baseline fragment navigation refusal",
                    "conditionId": condition_id, "fragment": fragment,
                    "candidateOperationalPass": True,
                    "candidateSamples": candidate_samples,
                    "phaseRecords": actual_phase_records}
        return {"policyPass": False, "status": "incomplete",
                "reason": "baseline worker failure", "policy": {},
                "nullDifference": 0, "quietLoadLimit": 0.25,
                "expectedPhaseRecords": len(gate.PHASES) * 50,
                "phaseRecords": actual_phase_records, "aggregate": None}
    return gate.evaluate_measurement_policy(reports, {**expected})


def _condition_result(policy: gate.JsonObject) -> gate.JsonObject:
    return {"formalAccepted": False, "performanceAccepted": False,
            "measurementExecuted": True,
            "comparisonStatus": policy.get("status") or "paired", "policy": policy}


def _known_fragment_failure_sequence(
    failures: Sequence[gate.JsonObject], condition_id: str, fragment: str,
) -> bool:
    if len(failures) != 5:
        return False
    first = failures[0]
    if (first.get("status") != "nonComparable"
            or first.get("reason") != "known baseline fragment navigation refusal"
            or first.get("conditionId") != condition_id
            or first.get("fragment") != fragment
            or first.get("actualExit") != 1 or first.get("sample") != 0
            or first.get("attempt") != 1
            or first.get("errorType") != "CalledProcessError"):
        return False
    return all(
        item.get("status") == "missing"
        and item.get("reason") == "baseline skipped after known fragment refusal"
        and item.get("afterFailure") == first
        for item in failures[1:]
    )
