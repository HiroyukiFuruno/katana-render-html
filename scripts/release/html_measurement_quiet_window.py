from __future__ import annotations

import json
import time
from collections.abc import Callable
from pathlib import Path
from unittest.mock import patch

import html_performance_host_load as host_load
import produce_html_performance_evidence as producer
from html_measurement_fixture_worker import WorkerFixture
from html_performance_host_load_test_support import cpu_times


def _probe(ratio: float) -> host_load.Probe:
    return host_load.Probe(ratio, 1.0, 1.0, 0, cpu_times(100 * ratio, 100 * (1 - ratio)))


class QuietWindowTest(WorkerFixture):
    def test_retry_checks_headroom_without_spending_an_attempt(self) -> None:
        probes = [_probe(0.24), _probe(0.24), _probe(0.17)]
        results = [(0.31, 1.0, cpu_times(31.0, 69.0)), (0.1, 1.0, cpu_times(10.0, 90.0))]
        with (
            patch.object(host_load, "start", side_effect=probes) as observed,
            patch.object(host_load, "finish", side_effect=results) as finish,
            patch("html_production_worker_observation._measurement_command",
                  side_effect=self.command_result()) as run,
        ):
            _, loads, attempts = producer.collect_worker_sample(
                self.build, 0, self.fixture, self.root / "reports.json", self.plan, 800, 600, 1,
                self.root, {}, self.logs, self.attempts,
            )
        self.assertEqual((observed.call_count, run.call_count), (3, 2))
        self.assertIs(finish.call_args.args[0], probes[2])
        self.assertEqual([item["accepted"] for item in attempts], [False, True])
        self.assertEqual([item["loadRatioBefore"] for item in attempts], [0.24, 0.17])
        self.assertEqual(loads, {"before": 0.17, "after": 0.1})

    def test_retry_uses_at_most_one_extra_interval(self) -> None:
        for attempt, ratios in [(1, [0.25]), (2, [0.20]), (2, [0.21, 0.25]), (3, [0.25, 0.24])]:
            probes = [_probe(ratio) for ratio in ratios]
            with self.subTest(attempt=attempt, ratios=ratios), patch.object(host_load, "start", side_effect=probes):
                self.assertIs(producer.await_quiet(attempt=attempt), probes[-1])

    def test_retry_discards_first_probe_when_second_is_busy(self) -> None:
        probes = [_probe(0.21), _probe(0.26), _probe(0.23)]
        with patch.object(host_load, "start", side_effect=probes), patch.object(time, "sleep") as sleep:
            self.assertIs(producer.await_quiet(attempt=3), probes[-1])
        sleep.assert_called_once_with(5)

    def test_retry_never_uses_stale_probe_if_observation_fails(self) -> None:
        with (
            patch.object(host_load, "start", side_effect=[_probe(0.23), host_load.NoObservation("missing")]),
            self.assertRaises(host_load.NoObservation),
        ):
            producer.await_quiet(attempt=2)

    def test_failed_observation_preserves_original_worker_interrupt(self) -> None:
        interrupt = KeyboardInterrupt()

        def abort(_args: list[str], *, lifecycle_sink: Callable[[Path], None], **_kwargs: object) -> None:
            lifecycle = self.root / "interrupted.json"
            lifecycle.write_text(json.dumps({"identity": {"pid": 4242}}))
            lifecycle_sink(lifecycle)
            raise interrupt

        failures: list[dict[str, object]] = []
        with (
            patch.object(host_load, "start", return_value=_probe(0.14)),
            patch("html_production_worker_observation._measurement_command", side_effect=abort) as run,
            patch.object(host_load, "finish", side_effect=OSError("cpu")),
            self.assertRaises(KeyboardInterrupt) as raised,
        ):
            producer.collect_worker_sample(
                self.build, 0, self.fixture, self.root / "reports.json", self.plan, 800, 600, 1,
                self.root, {}, self.logs, self.attempts, failures.extend,
            )
        self.assertIs(raised.exception, interrupt)
        run.assert_called_once()
        (record,) = failures
        self.assertIs(record["accepted"], False)
        self.assertEqual(record["errorType"], "KeyboardInterrupt")
        self.assertEqual(record["hostLoadErrorType"], "OSError")

    def test_retry_respects_remaining_budget(self) -> None:
        probe = _probe(0.24)
        with patch.object(host_load, "start", side_effect=[probe]), patch.object(time, "monotonic", return_value=1.0):
            self.assertIs(producer.await_quiet(1.5, attempt=2), probe)

    def test_retry_cannot_start_worker_after_deadline(self) -> None:
        now = 1.0

        def observe() -> host_load.Probe:
            nonlocal now
            now += 1.0 if now == 1.0 else 2.0
            return _probe(0.24)

        with (
            patch.object(host_load, "start", side_effect=observe),
            patch.object(time, "monotonic", side_effect=lambda: now),
            self.assertRaises(producer.BatchBudgetExhausted),
        ):
            producer.await_quiet(4.0, attempt=2)

    def test_confirmation_cannot_extend_the_quiet_window(self) -> None:
        late = host_load.Probe(0.19, 1.2, 900.1, 0, cpu_times(19.0, 81.0))
        with (
            patch.object(time, "monotonic", side_effect=[0.0, 898.9]),
            patch.object(host_load, "start", side_effect=[_probe(0.23), late]),
            self.assertRaises(producer.WorkerHostLoadExhausted),
        ):
            producer.await_quiet(attempt=2)

    def test_quiet_wait_uses_the_worker_load_limit(self) -> None:
        with patch.object(host_load, "start", side_effect=[host_load.Probe(0.3, 1.0, 1.0, 0, cpu_times(30.0, 70.0)),
                                                            host_load.Probe(0.25, 1.0, 2.0, 0, cpu_times(25.0, 75.0))]), \
             patch.object(time, "sleep") as sleep:
            self.assertEqual(producer.await_quiet().before, producer.MAX_WORKER_LOAD)
        sleep.assert_called_once_with(5)
        self.assertEqual(producer.MAX_WORKER_LOAD, 0.25)

    def test_quiet_window_timeout_is_resumable_host_load_failure(self) -> None:
        busy = host_load.Probe(0.3, 1.0, 1.0, 0, cpu_times(30.0, 70.0))
        with (
            patch.object(host_load, "start", return_value=busy),
            patch.object(time, "monotonic", side_effect=[0.0, 901.0]),
            patch.object(time, "sleep") as sleep,
            self.assertRaisesRegex(producer.WorkerHostLoadExhausted, "quiet load0.25 was not reached"),
        ):
            producer.await_quiet()
        sleep.assert_not_called()

    def test_condition_checkpoint_is_nonfinal_and_exclusive(self) -> None:
        folder = self.root / "condition"
        checkpoint = producer.write_condition_checkpoint(
            folder, {"fixture_sha256": "a" * 64}, {"formalAccepted": False},
            {"measurement_executed": True},
        )
        value = json.loads(Path(checkpoint["path"]).read_text())
        self.assertIs(value["formalAccepted"], False)
        self.assertIs(value["endpointValidated"], False)
        self.assertEqual(value["expected"]["fixture_sha256"], "a" * 64)
        self.assertEqual(value["result"]["formalAccepted"], False)
        self.assertTrue(value["manifest"]["measurement_executed"])
        with self.assertRaises(FileExistsError):
            producer.write_condition_checkpoint(
                folder, {"fixture_sha256": "b" * 64}, {}, {},
            )
