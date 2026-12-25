from __future__ import annotations

import json
import os
from unittest.mock import patch

import html_performance_host_load as host_load
import produce_html_performance_evidence as producer
import verify_html_performance_evidence as gate
from html_measurement_fixture_worker import WorkerFixture
from html_performance_host_load_test_support import cpu_times


class AttemptRecordTest(WorkerFixture):
    def test_elapsed_time_does_not_trigger_host_load_retry(self) -> None:
        with patch("html_production_worker_observation.await_quiet", return_value=host_load.Probe(0.1, 1.0, 1.0, 0, cpu_times(10.0, 90.0))), \
             patch.object(host_load, "finish", return_value=(0.1, 1.0, cpu_times(10.0, 90.0))), \
             patch("html_production_worker_observation._measurement_command",
                          side_effect=self.command_result(elapsed_ms=90_000.0)) as run:
            sample, _loads, attempts = producer.collect_worker_sample(
                self.build, 0, self.fixture, self.root / "reports.json", self.plan, 800, 600, 1,
                self.root, {"PATH": os.environ.get("PATH", "")}, self.logs, self.attempts,
            )
        self.assertEqual(sample["elapsed_ms"], 90_000.0)
        self.assertEqual(len(run.call_args_list), 1)
        self.assertIs(attempts[0]["accepted"], True)

    def test_worker_attempt_records_are_unique_across_arms_and_pairs(self) -> None:
        with patch("html_production_worker_observation.await_quiet", return_value=host_load.Probe(0.1, 1.0, 1.0, 0, cpu_times(10.0, 90.0))), \
             patch.object(host_load, "finish", return_value=(0.1, 1.0, cpu_times(10.0, 90.0))), \
             patch.object(gate, "sha256", wraps=gate.sha256) as digest, \
             patch("html_production_worker_observation._measurement_command",
                          side_effect=self.command_result()) as run:
            for arm in ("baseline", "candidate"):
                for pair in range(2):
                    attempt_directory = producer.worker_attempts_directory(
                        self.attempts, arm, pair,
                    )
                    producer.collect_worker_sample(
                        self.build, 0, self.fixture, self.root / "reports.json", self.plan,
                        800, 600, 1, self.root, {"PATH": os.environ.get("PATH", "")},
                        self.logs, attempt_directory,
                    )
        saved = list(self.attempts.rglob("attempt-0-1.json"))
        self.assertEqual(len(saved), 4)
        self.assertEqual(len({path.parent for path in saved}), 4)
        self.assertEqual(len(run.call_args_list), 4)
        self.assertEqual(sum(call.args == (self.binary,) for call in digest.call_args_list), 4)

    def test_pre_worker_binary_mismatch_is_recorded_without_launch(self) -> None:
        self.binary.write_bytes(b"changed before worker")
        with patch("html_production_worker_observation.await_quiet", return_value=host_load.Probe(0.1, 1.0, 1.0, 0, cpu_times(10.0, 90.0))), \
             patch("html_production_worker_observation._measurement_command") as run:
            with self.assertRaisesRegex(ValueError, "binary changed before measurement"):
                producer.collect_worker_sample(
                    self.build, 0, self.fixture, self.root / "reports.json", self.plan,
                    800, 600, 1, self.root, {"PATH": os.environ.get("PATH", "")},
                    self.logs, self.attempts,
                )
        run.assert_not_called()
        attempt = json.loads(next(self.attempts.glob("attempt-0-1.json")).read_text())
        actual_sha = gate.sha256(self.binary)
        self.assertEqual(attempt["binarySha256Before"], actual_sha)
        self.assertIsNone(attempt["binarySha256After"])
        self.assertEqual(attempt["reason"], "worker binary changed before measurement")
        self.assertIs(attempt["workerStarted"], False)
        self.assertIsNone(attempt["actualExit"])
        self.assertIsNone(attempt["hostLoad"]["intervalDuringSeconds"])
