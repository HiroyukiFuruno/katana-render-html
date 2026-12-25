from __future__ import annotations

from html_verify_baseline import baseline_arm_id
from html_verify_bundle import Bundle
from html_verify_fields import JsonObject
from html_verify_git import read_json
from html_verify_guard import require
from html_verify_json_fields import _object, _objects, _text
from html_verify_policy import _number
from html_verify_report import _validate_report
from html_verify_worker import (
    _validate_noncomparable_raw_streams,
    _validate_worker_lifecycle_identity,
)


def _validate_noncomparable_baseline_order(
    bundle: Bundle, expected: JsonObject, row: JsonObject, report: JsonObject,
    pair: int, fragment: str, failure: JsonObject,
) -> None:
    condition = _object(expected.get("catalogCondition"), "non-comparable catalog condition")
    condition_id = _text(condition.get("condition_id"), "non-comparable condition id")
    baseline_id = baseline_arm_id(expected)
    arm, samples = _validate_report(report, expected, allow_empty_samples=True)
    require(arm == baseline_id and samples == [] and report.get("sample_count") == 0
            and report.get("measurement_executed") is False,
            "non-comparable baseline report must contain no measured samples")
    require(row.get("arm") == "baseline" and row.get("pair_index") == pair
            and row.get("workerLoads") == [],
            "non-comparable baseline order contains measured worker loads")
    if pair > 0:
        missing: JsonObject = {
            "status": "missing",
            "reason": "baseline skipped after known fragment refusal",
            "afterFailure": failure,
        }
        require(row.get("load_ratio_before") is None and row.get("load_ratio_after") is None
                and row.get("status") == "missing" and row.get("failure") == missing
                and report.get("failure") == missing and row.get("workerAttempts") == [],
                "non-comparable skipped baseline row differs")
        return
    expected_failure: JsonObject = {
        "status": "nonComparable",
        "reason": "known baseline fragment navigation refusal",
        "conditionId": condition_id,
        "fragment": fragment,
        "sample": 0,
        "attempt": 1,
        "actualExit": 1,
        "errorType": "CalledProcessError",
    }
    require(failure == expected_failure and row.get("failure") == failure
            and report.get("failure") == failure and row.get("status") == "nonComparable",
            "non-comparable baseline failure classification differs")
    attempts = _objects(row.get("workerAttempts"), "non-comparable worker attempts")
    require(len(attempts) == 1, "known fragment refusal requires one failed worker attempt")
    _validate_noncomparable_worker_attempt(bundle, expected, row, attempts[0], fragment)


def _validate_noncomparable_worker_attempt(
    bundle: Bundle, expected: JsonObject, row: JsonObject,
    attempt: JsonObject, fragment: str,
) -> None:
    require(attempt.get("sample") == 0 and attempt.get("attempt") == 1
            and attempt.get("actualExit") == 1 and attempt.get("workerStarted") is True
            and attempt.get("accepted") is False
            and attempt.get("reason") == "worker command exited nonzero",
            "known baseline worker attempt identity differs")
    expected_arms = _object(expected.get("arms"), "expected arms")
    expected_arm = _object(expected_arms.get(baseline_arm_id(expected)),
                           "expected baseline arm")
    binary_sha = expected_arm.get("binary_sha256")
    require(attempt.get("binarySha256Before") == binary_sha
            and attempt.get("binarySha256After") == binary_sha,
            "known baseline worker binary differs")
    before = _number(attempt.get("loadRatioBefore"), "baseline worker load before")
    after = _number(attempt.get("loadRatioAfter"), "baseline worker load after")
    require(0 <= before <= 0.25 and 0 <= after <= 0.25,
            "known baseline worker load exceeded the quiet limit")
    lifecycle = _validated_noncomparable_attempt_lifecycle(bundle, attempt)
    _validate_noncomparable_lifecycle(bundle, expected, row, lifecycle, fragment)
    failed_loads = _objects(row.get("failedWorkerLoads"), "failed baseline worker loads")
    require(len(failed_loads) == 1
            and failed_loads[0] == {"before": before, "after": after}
            and row.get("load_ratio_before") == before
            and row.get("load_ratio_after") == after,
            "known baseline worker load observation differs")


def _validated_noncomparable_attempt_lifecycle(
    bundle: Bundle, attempt: JsonObject,
) -> JsonObject:
    record_ref = _object(attempt.get("attemptRecord"), "worker attempt record reference")
    record = read_json(bundle.file(record_ref))
    require(record == {key: value for key, value in attempt.items() if key != "attemptRecord"},
            "known baseline worker attempt record differs")
    lifecycle_ref = _object(attempt.get("lifecycle"), "worker lifecycle reference")
    require(record.get("lifecycle") == lifecycle_ref,
            "worker attempt lifecycle reference differs")
    return read_json(bundle.file(lifecycle_ref))


def _validate_noncomparable_lifecycle(
    bundle: Bundle, expected: JsonObject, row: JsonObject,
    lifecycle: JsonObject, fragment: str,
) -> None:
    _validate_worker_lifecycle_identity(expected, row, lifecycle, sample=0, exit_code=1)
    _validate_noncomparable_raw_streams(bundle, lifecycle, fragment)
