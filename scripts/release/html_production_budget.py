from __future__ import annotations

import os
import time
from pathlib import Path
from typing import TYPE_CHECKING

import html_performance_host_load as host_load
import html_performance_memory_policy as memory_policy
import verify_html_performance_evidence as gate
from html_production_interruption import BatchBudgetExhausted
from html_production_limits import BATCH_WORK_BUDGET_SECONDS

if TYPE_CHECKING:
    from html_production_run_contract import BatchSelection, ProductionRequest

_CONDITIONS_PER_PERIOD = 9
_PERIOD_LIMIT = 3
_CATALOG_SIZE = 84


def _require_batch_budget(deadline: float | None) -> None:
    if deadline is not None and time.monotonic() >= deadline:
        raise BatchBudgetExhausted("bounded HTML performance batch budget exhausted")


def _batch_mode(
    catalog_manifest_path: Path | None, max_conditions: int | None, resume_batch: Path | None,
) -> bool:
    return catalog_manifest_path is not None or max_conditions is not None or resume_batch is not None


def _batch_deadline(started_at: float, enabled: bool, selected_count: int) -> float | None:
    gate.require(type(selected_count) is int and 0 <= selected_count <= _CATALOG_SIZE, "batch selection count differs")
    # CIの全件計測はworkflowのタイムアウト内で完結させる。
    if selected_count == _CATALOG_SIZE and os.environ.get("GITHUB_ACTIONS") == "true":
        return None
    needed = (selected_count + _CONDITIONS_PER_PERIOD - 1) // _CONDITIONS_PER_PERIOD
    periods = min(_PERIOD_LIMIT, max(1, needed))
    return started_at + BATCH_WORK_BUDGET_SECONDS * periods if enabled else None


def full_local_catalog(request: ProductionRequest, selection: BatchSelection) -> bool:
    return (
        selection.batch_deadline is not None and request.fixed_reference
        and request.max_conditions is None and request.condition_ids is None
        and os.environ.get("GITHUB_ACTIONS") != "true"
        and len(selection.selected_ids) + len(selection.resumed_ids) == _CATALOG_SIZE
    )


def condition_deadline(initial: float | None, *, completed: int, full_local: bool) -> float | None:
    gate.require(type(completed) is int and 0 <= completed <= _CATALOG_SIZE, "completed count differs")
    if initial is None or not full_local:
        return initial
    # 初期の3枠を超えて今回完了した条件だけ、各試行で必須の事前・実行中の観測時間を除く。
    # 追加の負荷待ちや失敗した試行は作業時間に含め、進捗が止まれば期限も動かさない。
    extra = max(0, completed - _PERIOD_LIMIT * _CONDITIONS_PER_PERIOD)
    return initial + extra * memory_policy.SAMPLE_COUNT * 2 * host_load.INTERVAL_SECONDS
