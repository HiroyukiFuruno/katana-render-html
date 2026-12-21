from __future__ import annotations

import time

import html_performance_host_load as host_load
from html_production_budget import _require_batch_budget
from html_production_interruption import WorkerHostLoadExhausted
from html_production_limits import MAX_WORKER_LOAD


def await_quiet(batch_deadline: float | None = None) -> host_load.Probe:
    quiet_deadline = time.monotonic() + 900
    while True:
        _require_batch_budget(batch_deadline)
        probe = host_load.start()
        _require_batch_budget(batch_deadline)
        if probe.before <= MAX_WORKER_LOAD:
            return probe
        if time.monotonic() >= quiet_deadline:
            raise WorkerHostLoadExhausted("quiet load0.25 was not reached")
        sleep_seconds = 5.0
        if batch_deadline is not None:
            sleep_seconds = min(sleep_seconds, max(0.0, batch_deadline - time.monotonic()))
        time.sleep(sleep_seconds)
