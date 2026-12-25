"""次の観測の有効期間、スレッドと異常終了時の回収を検証する。"""
from __future__ import annotations

import threading
import unittest
from unittest.mock import patch

import html_performance_host_load as host_load
from html_production_observation_windows import observation_windows


class ObservationWindowsTests(unittest.TestCase):
    def setUp(self) -> None:
        self.now = 100.0
        self.probes: list[host_load.Probe] = []
        self.finished: list[host_load.Probe] = []
        self.started = threading.Event()
        self.fail_finish = False
        self.require_overlap = False
        self.next_load = 0.1
        self.enterContext(patch("time.monotonic", side_effect=lambda: self.now))
        self.enterContext(patch.object(host_load, "start", side_effect=self.start))
        self.enterContext(patch.object(host_load, "finish", side_effect=self.finish))

    def start(self) -> host_load.Probe:
        load, self.next_load = self.next_load, 0.1
        probe = host_load.Probe(load, 1.0, self.now, threading.get_ident(), {})
        self.probes.append(probe)
        if len(self.probes) == 2:
            self.started.set()
        return probe

    def finish(self, probe: host_load.Probe) -> tuple[float, float, dict[str, float]]:
        self.assertEqual(probe.thread_id, threading.get_ident())
        self.finished.append(probe)
        if self.require_overlap:
            self.assertTrue(self.started.wait(timeout=3))
        if self.fail_finish:
            raise RuntimeError("finish failed")
        return 0.1, 1.0, {}

    def test_disabled_context_has_no_observation_windows(self) -> None:
        with observation_windows(False) as windows:
            self.assertIsNone(windows)

    def test_each_start_and_finish_use_one_thread_without_reusing_other_counters(self) -> None:
        self.require_overlap = True
        with observation_windows(True) as windows:
            assert windows is not None
            first = windows.begin(0, 1, None)
            self.assertEqual(len(self.probes), 1)
            windows.finish(first, 0, prefetch=True)
            second = windows.begin(1, 1, None)
            self.assertIs(second, self.probes[1])
            self.assertNotEqual(first.thread_id, second.thread_id)
            windows.finish(second, 1, prefetch=False)
        self.assertEqual(self.probes, self.finished)

    def test_expired_mismatched_and_retry_observations_are_not_reused(self) -> None:
        for sample, attempt, delay in ((1, 1, 0.5), (2, 1, 0), (1, 2, 0)):
            with self.subTest(sample=sample, attempt=attempt, delay=delay), observation_windows(True) as windows:
                assert windows is not None
                self.probes.clear()
                self.started.clear()
                first = windows.begin(0, 1, None)
                windows.finish(first, 0, prefetch=True)
                self.assertTrue(self.started.wait(timeout=3))
                self.now += delay
                replacement = windows.begin(sample, attempt, None)
                self.assertIs(replacement, self.probes[2])
                windows.finish(replacement, sample, prefetch=False)

    def test_end_long_worker_and_deadline_do_not_start_another_observation(self) -> None:
        for sample, elapsed, budget in ((4, 0, 10), (1, 1, 10), (2, 0, 1)):
            with self.subTest(sample=sample), observation_windows(True) as windows:
                assert windows is not None
                self.probes.clear()
                first = windows.begin(sample, 1, self.now + budget)
                self.now += elapsed
                windows.finish(first, sample, prefetch=True)
            self.assertEqual(len(self.probes), 1)

    def test_high_preceding_load_cannot_be_accepted(self) -> None:
        with observation_windows(True) as windows, patch("time.sleep") as sleep:
            assert windows is not None
            first = windows.begin(0, 1, None)
            self.next_load = 0.3
            windows.finish(first, 0, prefetch=True)
            replacement = windows.begin(1, 1, None)
            self.assertIs(replacement, self.probes[2])
            sleep.assert_called_once_with(5.0)
            windows.finish(replacement, 1, prefetch=False)

    def test_unmatched_finish_is_rejected(self) -> None:
        with observation_windows(True) as windows, self.assertRaisesRegex(RuntimeError, "does not match"):
            assert windows is not None
            windows.finish(windows.begin(0, 1, None), 1, prefetch=True)

    def test_finish_error_joins_both_threads(self) -> None:
        self.fail_finish = True
        self.require_overlap = True
        with self.assertRaisesRegex(RuntimeError, "finish failed"), observation_windows(True) as windows:
            assert windows is not None
            windows.finish(windows.begin(0, 1, None), 0, prefetch=True)
        live = {t.ident for t in threading.enumerate()}
        self.assertEqual(len(self.probes), 2)
        self.assertFalse(live.intersection(p.thread_id for p in self.probes))
