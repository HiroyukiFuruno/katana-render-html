from __future__ import annotations

from pathlib import Path
from typing import cast

from html_verify_attempt_model import AttemptRecord, WorkerReports
from html_verify_bundle import Bundle
from html_verify_contracts import SourceContract
from html_verify_fields import JsonObject
from html_verify_guard import require
from html_verify_json_fields import _object, _objects, _text
from html_verify_memory import _require_v2_memory_policy
from html_verify_numbers import _integer
from html_verify_policy import PHASES
from html_verify_policy_gate import evaluate_measurement_policy
from html_verify_summary import _validated_attempt_summary


def assess_reports(
    bundle: Bundle, root: Path, record: AttemptRecord, source: SourceContract, plan: JsonObject,
    reports: WorkerReports, memory_policy_version: str | None,
    memory_assessment_sink: list[JsonObject] | None, memory_exception_sink: list[JsonObject] | None,
    memory_acceptance_sink: list[bool] | None, allow_memory_rejected: bool,
) -> JsonObject:
    expected, result, manifest = record.expected, record.result, record.manifest
    catalog_expected = expected.get("catalogCondition")
    paths, candidate_reports, fixed_reference_rows, is_non_comparable, non_comparable_failure, non_comparable_fragment = reports
    if fixed_reference_rows is not None:
        from html_performance_frozen_projection import compare_candidate_reports
        from html_performance_retention_evidence import read_retained_rss

        require(catalog_expected is not None and not is_non_comparable, "fixed reference requires a catalog condition")
        canonical = compare_candidate_reports(fixed_reference_rows, plan, expected, paths,
                                              read_retained_rss(bundle, expected))
        require(result.get("memoryPolicy") == canonical, "fixed reference policy differs from raw observations")
        accepted = canonical.get("policyPass") is True
        require(result.get("policy") == {"version": canonical["version"], "policyPass": accepted,
                                        "phaseRecords": len(PHASES) * 25},
                "fixed reference policy summary differs")
        require(accepted or allow_memory_rejected, "fixed reference time or memory regression")
        if memory_acceptance_sink is not None:
            memory_acceptance_sink.append(accepted)
        return _validated_attempt_summary(expected, source, "fixedReference", candidate_samples=25,
                                          sample_records=25, phase_records=len(PHASES) * 25)
    if is_non_comparable:
        condition = _object(catalog_expected, "non-comparable catalog condition")
        condition_id = _text(condition.get("condition_id"), "non-comparable condition id")
        first_failure = cast(JsonObject, non_comparable_failure)
        expected_failures: list[JsonObject] = [first_failure]
        expected_failures.extend({
            "status": "missing",
            "reason": "baseline skipped after known fragment refusal",
            "afterFailure": first_failure,
        } for _ in range(4))
        require(manifest.get("failures") == expected_failures,
                "non-comparable skipped baseline slots differ")
        require(len(candidate_reports) == 5
                and sum(len(_objects(row["samples"], "candidate samples"))
                        for row in candidate_reports) == 25,
                "non-comparable candidate requires all 25 samples")
        expected_policy: JsonObject = {
            "status": "nonComparable",
            "policyPass": False,
            "reason": "known baseline fragment navigation refusal",
            "conditionId": condition_id,
            "fragment": non_comparable_fragment,
            "candidateOperationalPass": True,
            "candidateSamples": 25,
            "phaseRecords": len(PHASES) * 25,
        }
        require(result.get("policy") == expected_policy,
                "saved non-comparable candidate policy differs")
        memory_accepted = _require_v2_memory_policy(
            bundle, expected, result, paths, non_comparable=True,
            root=root,
            policy_version=memory_policy_version, assessment_sink=memory_assessment_sink,
            exception_sink=memory_exception_sink,
            allow_rejected=allow_memory_rejected,
        )
        if memory_acceptance_sink is not None:
            memory_acceptance_sink.append(memory_accepted)
        return _validated_attempt_summary(
            expected, source, "nonComparable", candidate_samples=25,
            sample_records=25,
            phase_records=len(PHASES) * 25,
        )
    canonical_policy = evaluate_measurement_policy(paths, expected)
    aggregate = _object(canonical_policy["aggregate"], "canonical aggregate")
    require(aggregate["measurement_executed"] is True, "actual measurements absent")
    saved = _object(result["policy"], "measurement policy")
    require(saved == canonical_policy, "saved paired policy differs from raw reports")
    memory_accepted = _require_v2_memory_policy(
        bundle, expected, result, paths, non_comparable=False,
        root=root,
        policy_version=memory_policy_version, assessment_sink=memory_assessment_sink,
        exception_sink=memory_exception_sink,
        allow_rejected=allow_memory_rejected,
    )
    if memory_acceptance_sink is not None:
        memory_acceptance_sink.append(memory_accepted)
    if not memory_accepted and "memoryPolicy" not in result:
        require(canonical_policy["policyPass"] is True, "paired time/RSS regression")
    require(result.get("comparisonStatus") == "paired",
            "paired condition comparison status differs")
    arms = _object(aggregate["arms"], "aggregate arms")
    arm_values = [_object(value, "aggregate arm") for value in arms.values()]
    require(all(a["sample_count"] == 25 and all(
        _object(
            _object(a["phases"], "aggregate phases")[phase],
            f"{phase} aggregate",
        )["sample_count"] == 25
        for phase in PHASES
    ) for a in arm_values), f"{len(PHASES) * 50} phase records required")
    # 診断用acceptance:falseは許可し、生データの20条件だけで受理する。
    return _validated_attempt_summary(
        expected, source, "paired", candidate_samples=25, sample_records=50,
        phase_records=_integer(canonical_policy.get("phaseRecords"),
                               "paired phase record count"),
    )
