from __future__ import annotations

from pathlib import Path

from html_verify_bundle import Bundle
from html_verify_capture_conditions import validate_condition_scores
from html_verify_capture_evidence import authenticate_captures
from html_verify_contract_constants import NON_COMPARABLE_BASELINE_FRAGMENT_FAILURES
from html_verify_contracts import SharedCurrentSource
from html_verify_current import current_source
from html_verify_fields import GitQuery, JsonObject
from html_verify_guard import require
from html_verify_json_fields import _object, _text
from html_verify_numbers import _integer
from html_verify_policy import PHASES


def catalog_result(
    bundle: Bundle, root: Path, git_query: GitQuery | None, head: str, values: list[JsonObject],
    fixed_rows: JsonObject | None, exceptions: list[JsonObject] | None, memory_summary: JsonObject,
    first_expected: JsonObject, remote_context: object, diagnostic_catalog: bool,
    shared_source: SharedCurrentSource | None, shared_before: JsonObject | None,
) -> JsonObject:
    non_comparable_ids = {
        _text(_object(value["catalogCondition"], "catalog condition")["condition_id"],
              "non-comparable condition id")
        for value in values if value.get("comparisonStatus") == "nonComparable"
    }
    paired_conditions = sum(value.get("comparisonStatus") == "paired" for value in values)
    non_comparable_conditions = len(non_comparable_ids)
    fixed_conditions = sum(value.get("comparisonStatus") == "fixedReference" for value in values)
    require(
        (fixed_rows is not None and fixed_conditions == 84 and paired_conditions == non_comparable_conditions == 0)
        or (fixed_rows is None and paired_conditions == 84 and non_comparable_conditions == 0)
        or (fixed_rows is None and paired_conditions == 72
            and non_comparable_ids == set(NON_COMPARABLE_BASELINE_FRAGMENT_FAILURES)),
        "catalog performance comparison coverage differs",
    )
    candidate_samples = sum(_integer(value.get("candidateSamples"),
                                      "candidate sample count") for value in values)
    sample_records = sum(_integer(value.get("sampleRecords"),
                                   "sample record count") for value in values)
    phase_records = sum(_integer(value.get("phaseRecords"),
                                 "condition phase record count") for value in values)
    expected_samples = 84 * 25 + paired_conditions * 25
    require(candidate_samples == 84 * 25 and sample_records == expected_samples
            and phase_records == sample_records * len(PHASES),
            "catalog candidate/sample/phase totals differ")
    catalog_plan, manifest, validation = authenticate_captures(
        bundle, root, values, first_expected, remote_context, diagnostic_catalog,
    )
    minimum_score = validate_condition_scores(bundle, catalog_plan, manifest, validation, values)
    if shared_source is not None and shared_before is not None:
        require(current_source(root, shared_before, git_query=git_query) == shared_source.records,
                "source changed during catalog verification")
    result: JsonObject = {"head": head, "checks": 1680,
            "phaseRecords": phase_records, "sampleRecords": sample_records,
            "candidateSamples": candidate_samples,
            "conditions": 84, "candidateConditions": 84,
            "pairedConditions": paired_conditions,
            "nonComparableConditions": non_comparable_conditions,
            "htmlStage90": {"threshold": 90, "minimumScore": minimum_score,
                            "acceptance": validation["acceptance"],
                            "fontIdentityEquivalence": validation["fontIdentityEquivalence"]},
            "performanceNonregression": not bool(exceptions), **memory_summary}
    if exceptions:
        result["releaseAcceptance"] = {
            "kind": "issue-126-initial-rss-exception-v1",
            "memoryPolicyExceptions": exceptions,
        }
    return result
