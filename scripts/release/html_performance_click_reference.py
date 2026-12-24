"""変更を認めた18条件だけに、保存済みの操作結果の照合を追加する。"""

from __future__ import annotations

import hashlib
import json
from pathlib import Path

from html_performance_click_identity import click_digest
from html_performance_click_reports import ClickReports
import html_performance_frozen_reference as frozen
import verify_html_performance_evidence as gate

_PATH = "docs/performance/html-performance-click-reference.json"
_REFERENCE = "70a96b6fa11a97e402095b8ec82a165db84314c2a9c4f839390ca6adc4ffc28f"
_CLICK_REFERENCE = "d823a59af3ef594cb8ebb2957a80cb39d4b7726015d32c1337ab858d6f6afd72"


class ClickCondition(dict[str, object]):
    """元の測定値に手を加えず、この測定に対応する操作の読取方法を保持する。"""

    def __init__(self, row: gate.JsonObject, reports: ClickReports, behavior: str) -> None:
        super().__init__(row)
        self._reports = reports
        self._behavior = behavior

    def matches(self, plan: gate.JsonObject) -> bool:
        return click_digest(plan, self._reports.read(plan)) == self._behavior


def matches_operation(row: gate.JsonObject, plan: gate.JsonObject) -> bool:
    if isinstance(row, ClickCondition):
        return row.matches(plan)
    return row.get("operationIdentitySha256") == frozen.operation_identity(plan)


def bind_conditions(rows: gate.JsonObject, reference_sha: str, reports: ClickReports) -> gate.JsonObject:
    if reference_sha != _REFERENCE:
        return rows
    raw = (Path(__file__).resolve().parents[2] / _PATH).read_bytes()
    gate.require(hashlib.sha256(raw).hexdigest() == _CLICK_REFERENCE,
                 "reviewed click reference changed")
    master = gate._object(json.loads(raw, object_pairs_hook=gate.unique_object), "click reference")
    entries = gate._object(master.get("conditions"), "click conditions")
    gate.require(master.get("schema") == "krr-html-click-reference-v1"
                 and master.get("referenceSha256") == reference_sha
                 and len(entries) == 18 and entries.keys() <= rows.keys(),
                 "click reference scope differs")
    result = rows.copy()
    for name, value in entries.items():
        record = gate._object(value, "click reference record")
        row = gate._object(rows[name], "frozen condition")
        gate.require(record["planSha256"] == row["operationPlanSha256"],
                     "click reference does not match frozen operation")
        expected = gate._text(record["behaviorSha256"], "original click digest")
        gate.digest(expected)
        result[name] = ClickCondition(row, reports, expected)
    return result
