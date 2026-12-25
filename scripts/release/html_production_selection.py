from __future__ import annotations

from collections.abc import Mapping, Sequence

import verify_html_performance_evidence as gate
from html_production_pins import FilePin


def _row_condition_id(row: Mapping[str, object]) -> str:
    return gate._text(row.get("condition_id"), "measurement condition id")


def _checked_requested_ids(
    condition_ids: Sequence[str] | None, limit: int | None,
) -> set[str] | None:
    if condition_ids is None:
        return None
    gate.require(limit is None, "condition ids cannot be combined with batch max conditions")
    gate.require(not isinstance(condition_ids, (str, bytes)) and bool(condition_ids),
                 "condition ids must be a nonempty sequence")
    gate.require(all(isinstance(value, str) and value for value in condition_ids),
                 "condition ids must be nonempty strings")
    selected = set(condition_ids)
    gate.require(len(selected) == len(condition_ids), "condition ids are duplicated")
    return selected


def _select_batch_rows(
    rows: Sequence[gate.JsonObject], completed_ids: set[str], limit: int | None,
    condition_ids: Sequence[str] | None = None, *, partial_condition_id: str | None = None,
) -> list[gate.JsonObject]:
    ids = [_row_condition_id(row) for row in rows]
    gate.require(len(ids) == len(set(ids)), "measurement condition ids are duplicated")
    gate.require(completed_ids <= set(ids), "resume batch contains an unknown condition")
    gate.require(limit is None or type(limit) is int and 0 < limit <= 84,
                 "batch max conditions requires a catalog and is between 1 and 84")
    selected = _checked_requested_ids(condition_ids, limit)
    if selected is not None:
        gate.require(selected <= set(ids), "requested condition id is not in the catalog")
        gate.require(not selected & completed_ids,
                     "requested condition id already has a recorded attempt; use a fresh run")
    remaining = [row for row in rows
                 if _row_condition_id(row) not in completed_ids
                 and (selected is None or _row_condition_id(row) in selected)]
    if partial_condition_id is not None:
        matching = [index for index, row in enumerate(remaining)
                    if _row_condition_id(row) == partial_condition_id]
        gate.require(len(matching) == 1, "resume the interrupted condition first")
        remaining.insert(0, remaining.pop(matching[0]))
    return remaining if limit is None else remaining[:limit]


def _catalog_ordered_attempts(
    catalog_ids: Sequence[str], attempt_ids: Sequence[str], attempts: Sequence[dict[str, FilePin]],
) -> list[dict[str, FilePin]]:
    by_id = dict(zip(attempt_ids, attempts, strict=True))
    catalog = set(catalog_ids)
    gate.require(len(catalog) == len(catalog_ids), "catalog condition ids are duplicated")
    gate.require(len(by_id) == len(attempt_ids), "batch attempts contain duplicate conditions")
    gate.require(by_id.keys() <= catalog, "batch attempts contain an unknown condition")
    return [by_id[condition_id] for condition_id in catalog_ids if condition_id in by_id]
