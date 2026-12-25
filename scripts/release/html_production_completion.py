from __future__ import annotations

from collections.abc import Iterable, Sequence
from pathlib import Path

import verify_html_performance_evidence as gate
from html_production_acceptance import _batch_policy_accepted
from html_production_contracts import ExpectedPerformance
from html_production_pins import FilePin
from html_production_selection import _row_condition_id


def _completed_batch_ids(
    resumed_ids: Iterable[str], planned_rows: Sequence[gate.JsonObject],
    completed_rows: Sequence[gate.JsonObject],
    results: Sequence[tuple[Path, ExpectedPerformance, gate.JsonObject, FilePin]],
    *, host_load_skipped_ids: frozenset[str] = frozenset(),
) -> list[str]:
    gate.require(host_load_skipped_ids <= {_row_condition_id(row) for row in planned_rows},
                 "host-load skipped rows were not planned")
    eligible_rows = [row for row in planned_rows
                     if _row_condition_id(row) not in host_load_skipped_ids]
    gate.require(list(completed_rows) == eligible_rows[:len(completed_rows)],
                 "batch completed rows are not a planned prefix")
    gate.require(len(completed_rows) == len(results),
                 "batch completed rows differ from measured results")
    ids = list(resumed_ids)
    for row, (_, _, result, _) in zip(completed_rows, results, strict=True):
        policy = gate._object(result.get("policy"), "condition policy")
        status = result.get("comparisonStatus")
        if (status in ("paired", "fixedReference") and policy.get("status") is None
                or status == "nonComparable" and policy.get("conditionId") == _row_condition_id(row)):
            if _batch_policy_accepted(None, [result], True):
                ids.append(_row_condition_id(row))
    gate.require(len(ids) == len(set(ids)), "batch complete conditions are duplicated")
    return ids


def _measured_phase_record_count(
    results: Sequence[tuple[Path, ExpectedPerformance, gate.JsonObject, FilePin]],
) -> int:
    count = 0
    for _, _, result, _ in results:
        policy = gate._object(result.get("policy"), "condition policy")
        measured = gate._integer(policy.get("phaseRecords"), "measured phase records")
        gate.require(measured >= 0, "measured phase records must be non-negative")
        count += measured
    return count


def _saved_phase_record_count(results: Sequence[gate.JsonObject]) -> int:
    count = 0
    for result in results:
        policy = gate._object(result.get("policy"), "condition policy")
        measured = gate._integer(policy.get("phaseRecords"), "measured phase records")
        gate.require(measured >= 0, "measured phase records must be non-negative")
        count += measured
    return count
