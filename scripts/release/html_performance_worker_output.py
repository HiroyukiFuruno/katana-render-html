"""再開後のレポート保存先と実際のワーカー起動引数を区別する。"""
from __future__ import annotations

from pathlib import Path
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from verify_html_performance_evidence import JsonObject


def invocation_order(expected: JsonObject, order: JsonObject) -> JsonObject:
    if "workerOutput" not in order:
        return order

    from verify_html_performance_evidence import _text, require

    report = Path(_text(order.get("output"), "worker report output"))
    original = Path(_text(order["workerOutput"], "resumed worker output"))
    require(
        expected.get("fixedReferenceRef") is not None and order.get("arm") == "candidate"
        and report.is_absolute() and original.is_absolute() and original != report
        and ".." not in original.parts and ".." not in report.parts
        and original.parent.name == report.parent.name == "reports"
        and original.name == report.name,
        "resumed worker output differs",
    )
    # 元の指示と保存済みの引数はそのままにし、照合にだけ起動時の出力先を使う。
    return {**order, "output": str(original)}
