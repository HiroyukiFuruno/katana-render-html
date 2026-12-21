from __future__ import annotations

import os
import time
from pathlib import Path

import verify_html_performance_evidence as gate
from html_production_interruption import BatchBudgetExhausted
from html_production_limits import BATCH_WORK_BUDGET_SECONDS


def _require_batch_budget(deadline: float | None) -> None:
    if deadline is not None and time.monotonic() >= deadline:
        raise BatchBudgetExhausted("bounded HTML performance batch budget exhausted")


def _batch_mode(
    catalog_manifest_path: Path | None, max_conditions: int | None, resume_batch: Path | None,
) -> bool:
    return catalog_manifest_path is not None or max_conditions is not None or resume_batch is not None


def _batch_deadline(started_at: float, enabled: bool, selected_count: int) -> float | None:
    gate.require(type(selected_count) is int and 0 <= selected_count <= 84, "batch selection count differs")
    # CIの全件計測はworkflowのタイムアウト内で完結させる。
    if selected_count == 84 and os.environ.get("GITHUB_ACTIONS") == "true":
        return None
    periods = min(3, max(1, (selected_count + 8) // 9))
    return started_at + BATCH_WORK_BUDGET_SECONDS * periods if enabled else None
