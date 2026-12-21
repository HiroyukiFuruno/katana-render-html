from __future__ import annotations

from collections.abc import Mapping, Sequence
from typing import cast

import verify_html_performance_evidence as gate
from html_production_catalog_types import Viewport
from html_production_provenance_types import ArmPin, Provenance


def _build_worker_report(
    expected: Mapping[str, object], row: Mapping[str, object], arms: Mapping[str, ArmPin],
    raw_arm: str, pair: int, viewport: Viewport,
    samples: Sequence[gate.JsonObject], failure: gate.JsonObject | None,
) -> gate.JsonObject:
    provenance = cast(Provenance, expected["provenance"])
    report: gate.JsonObject = {
        "arm": raw_arm, "pair_index": pair, "measurement_executed": bool(samples),
        "sample_count": len(samples), "source_sha256": expected["fixture_sha256"],
        "operation_plan_sha256": expected["operation_plan_sha256"],
        "operation": expected["operation"],
        "expected_dom_state_sha256": expected["expected_dom_state_sha256"],
        "viewport": viewport,
        "provenance": {**provenance,
            "binary_sha256": arms[raw_arm]["binary_sha256"],
            "source_snapshot_sha256": arms[raw_arm]["source_snapshot_sha256"],
            "deps_lock_sha256": arms[raw_arm]["lock_sha256"]},
        "samples": list(samples),
    }
    if failure is not None:
        report["failure"] = failure
    if row["catalog"]:
        report.update({"condition_id": row["condition_id"], "case_id": row["case_id"],
            "state": row["state"], "operation_kind": row["operation_kind"],
            "operation_evidence_ref": row["operation_evidence"],
            "catalog_condition": expected["catalogCondition"]})
    return report
