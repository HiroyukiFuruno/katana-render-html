"""描画プロセス終了後の観測と次の試行の事前観測だけを重ねる。"""
from __future__ import annotations

import time
from collections.abc import Iterator
from concurrent.futures import Future, ThreadPoolExecutor
from contextlib import ExitStack, contextmanager

import html_performance_host_load as host_load
from html_production_quiet_window import await_quiet


class ObservationWindows:
    def __init__(self, stack: ExitStack) -> None:
        # psutil が保持する前回のCPUカウンタはスレッド単位。前後は必ず同じスレッドで読む。
        self._lanes = [stack.enter_context(ThreadPoolExecutor(max_workers=1)) for _ in range(2)]
        self._pending: tuple[int, Future[host_load.Probe]] | None = None
        self._active: tuple[int, host_load.Probe] | None = None
        self._deadline: float | None = None

    def begin(self, sample: int, attempt: int, batch_deadline: float | None) -> host_load.Probe:
        if self._active is not None:
            raise RuntimeError("previous measurement has not finished")
        lane = self._lanes[sample % 2]
        pending, self._pending = self._pending, None
        initial = None
        if pending is not None:
            number, future = pending
            handoff = time.monotonic()
            candidate = future.result()
            # 前の結果を保存する間に観測が完了していたら、直前の負荷としては使えない。
            if number == sample and attempt == 1 and candidate.started_at >= handoff:
                initial = candidate

        def observe() -> host_load.Probe:
            nonlocal initial
            if initial is not None:
                fresh, initial = initial, None
                return fresh
            return lane.submit(host_load.start).result()

        probe = await_quiet(batch_deadline, attempt=attempt, observe=observe)
        self._active = (sample, probe)
        self._deadline = batch_deadline
        return probe

    def finish(self, probe: host_load.Probe, sample: int, *,
               prefetch: bool) -> tuple[float, float, dict[str, float]]:
        active, self._active = self._active, None
        if active is None or active[0] != sample or active[1] is not probe:
            raise RuntimeError("worker CPU observation does not match its start")
        now = time.monotonic()
        enough_time = self._deadline is None or now + host_load.INTERVAL_SECONDS < self._deadline
        if prefetch and sample < 4 and enough_time and now - probe.started_at < host_load.INTERVAL_SECONDS:
            other = self._lanes[(sample + 1) % 2]
            self._pending = sample + 1, other.submit(host_load.start)
        return self._lanes[sample % 2].submit(host_load.finish, probe).result()

    def drain(self) -> None:
        pending, self._pending = self._pending, None
        if pending is not None:
            pending[1].result()


@contextmanager
def observation_windows(enabled: bool) -> Iterator[ObservationWindows | None]:
    if not enabled:
        yield None
        return
    with ExitStack() as stack:
        windows = ObservationWindows(stack)
        yield windows
        windows.drain()
