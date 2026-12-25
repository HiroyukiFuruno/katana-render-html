"""計測の中断と、別の条件へ進める場合を判定する。"""
from __future__ import annotations

from dataclasses import dataclass


class WorkerHostLoadExhausted(ValueError):
    """CPU負荷で採用できる試行が得られなかった。"""


class BatchBudgetExhausted(RuntimeError):
    """A bounded batch stopped before starting another measurement process."""


@dataclass(frozen=True, slots=True)
class InterruptionPolicy:
    batch_mode: bool
    fixed_reference: bool
    fixed_epoch: bool

    @property
    def saves_progress(self) -> bool:
        return self.batch_mode and self.fixed_reference and not self.fixed_epoch

    def can_defer(
        self,
        error: BaseException,
        *,
        resuming: bool,
        checkpoint_saved: bool,
        attempts_recorded: bool,
    ) -> bool:
        # 受領書が指せる中断条件は一つだけ。次の中断で採用済みの試行を上書きさせない。
        return (
            self.saves_progress
            and isinstance(error, WorkerHostLoadExhausted)
            and attempts_recorded
            and not resuming
            and not checkpoint_saved
        )
