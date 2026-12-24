from __future__ import annotations

import time
from collections.abc import Callable

import html_performance_host_load as host_load
from html_production_budget import _require_batch_budget
from html_production_interruption import WorkerHostLoadExhausted
from html_production_limits import MAX_WORKER_LOAD

# 再試行前に20%を超えた場合の観測中の超過は87/217回、20%以下は19/166回。
_RETRY_CONFIRM_ABOVE = 0.20


def await_quiet(batch_deadline: float | None = None, *, attempt: int = 1,
                observe: Callable[[], host_load.Probe] | None = None) -> host_load.Probe:
    quiet_deadline = time.monotonic() + 900
    deadline = quiet_deadline if batch_deadline is None else min(batch_deadline, quiet_deadline)
    confirm = attempt > 1
    while True:
        _require_batch_budget(batch_deadline)
        probe = host_load.start() if observe is None else observe()
        _require_batch_budget(batch_deadline)
        if probe.started_at >= quiet_deadline:
            raise WorkerHostLoadExhausted("quiet load0.25 was not reached")
        if probe.before <= MAX_WORKER_LOAD:
            # 追加観測は再試行ごとに一度。直近のCPUカウンタから計測を開始する。
            if (confirm and probe.before > _RETRY_CONFIRM_ABOVE
                    and time.monotonic() + host_load.INTERVAL_SECONDS < deadline):
                confirm = False
                continue
            return probe
        remaining = deadline - time.monotonic()
        if remaining <= 0:
            _require_batch_budget(batch_deadline)
            raise WorkerHostLoadExhausted("quiet load0.25 was not reached")
        time.sleep(min(5.0, remaining))
