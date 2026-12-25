from __future__ import annotations

import json
import os
import subprocess
from unittest.mock import patch

import html_performance_host_load as host_load
import produce_html_performance_evidence as producer
from html_measurement_fixture_worker import WorkerFixture
from html_performance_host_load_test_support import cpu_times


class CpuExhaustionTest(WorkerFixture):
    def test_persistent_host_load_stops_after_three_recorded_attempts(self) -> None:
        with patch("html_production_worker_observation.await_quiet", return_value=host_load.Probe(0.1, 1.0, 1.0, 0, cpu_times(10.0, 90.0))), \
             patch.object(host_load, "finish", return_value=(0.3, 1.0, cpu_times(30.0, 70.0))), \
             patch("html_production_worker_observation._measurement_command",
                          side_effect=self.command_result()) as run:
            with self.assertRaisesRegex(ValueError, "host load remained above limit"):
                producer.collect_worker_sample(
                    self.build, 0, self.fixture, self.root / "reports.json", self.plan, 800, 600, 1,
                    self.root, {"PATH": os.environ.get("PATH", "")}, self.logs, self.attempts,
                )
        self.assertEqual(len(run.call_args_list), 3)
        self.assertEqual(len(list(self.attempts.glob("*.json"))), 3)

    def test_worker_binary_change_is_distinct_and_immediate(self) -> None:
        with patch("html_production_worker_observation.await_quiet", return_value=host_load.Probe(0.1, 1.0, 1.0, 0, cpu_times(10.0, 90.0))), \
             patch.object(host_load, "finish", return_value=(0.1, 1.0, cpu_times(10.0, 90.0))), \
             patch("html_production_worker_observation._measurement_command",
                          side_effect=self.command_result(mutate_binary=True)) as run:
            with self.assertRaisesRegex(ValueError, "worker binary changed during measurement"):
                producer.collect_worker_sample(
                    self.build, 0, self.fixture, self.root / "reports.json", self.plan, 800, 600, 1,
                    self.root, {"PATH": os.environ.get("PATH", "")}, self.logs, self.attempts,
                )
        self.assertEqual(len(run.call_args_list), 1)
        attempt = json.loads(next(self.attempts.glob("*.json")).read_text())
        self.assertNotEqual(attempt["binarySha256Before"], attempt["binarySha256After"])

    def test_worker_failure_preserves_exit_and_is_not_retried(self) -> None:
        with patch("html_production_worker_observation.await_quiet", return_value=host_load.Probe(0.1, 1.0, 1.0, 0, cpu_times(10.0, 90.0))), \
             patch.object(host_load, "finish", return_value=(0.1, 1.0, cpu_times(10.0, 90.0))), \
             patch("html_production_worker_observation._measurement_command",
                          side_effect=self.command_result(returncode=7)) as run:
            with self.assertRaises(subprocess.CalledProcessError) as caught:
                producer.collect_worker_sample(
                    self.build, 0, self.fixture, self.root / "reports.json", self.plan, 800, 600, 1,
                    self.root, {"PATH": os.environ.get("PATH", "")}, self.logs, self.attempts,
                )
        self.assertEqual(caught.exception.returncode, 7)
        self.assertEqual(caught.exception.output, json.dumps({
            "sample": 0, "viewport": self.viewport, "elapsed_ms": 1.0,
        }).encode())
        self.assertEqual(caught.exception.stderr, b"worker stderr")
        self.assertEqual(len(run.call_args_list), 1)
        attempt = json.loads(next(self.attempts.glob("*.json")).read_text())
        self.assertEqual(attempt["actualExit"], 7)
        self.assertIs(attempt["accepted"], False)
