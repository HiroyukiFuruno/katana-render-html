from __future__ import annotations

import json
import os
import subprocess
from collections.abc import Callable, Sequence
from pathlib import Path
from unittest.mock import patch

import html_performance_host_load as host_load
import produce_html_performance_evidence as producer
from html_measurement_fixture_worker import WorkerFixture
from html_performance_host_load_test_support import cpu_times


class WorkerStartTest(WorkerFixture):
    def test_worker_start_is_unknown_when_launch_has_no_pid_record(self) -> None:
        def fail_before_spawn(*_args: object, **_kwargs: object) -> None:
            raise FileNotFoundError("worker executable unavailable")

        with patch("html_production_worker_observation.await_quiet", return_value=host_load.Probe(0.1, 1.0, 1.0, 0, cpu_times(10.0, 90.0))), \
             patch.object(host_load, "finish", return_value=(0.1, 1.0, cpu_times(10.0, 90.0))), \
             patch("html_production_worker_observation._measurement_command", side_effect=fail_before_spawn):
            with self.assertRaisesRegex(FileNotFoundError, "worker executable unavailable"):
                producer.collect_worker_sample(
                    self.build, 0, self.fixture, self.root / "reports.json", self.plan,
                    800, 600, 1, self.root, {"PATH": os.environ.get("PATH", "")},
                    self.logs, self.attempts,
                )
        attempt = json.loads(next(self.attempts.glob("attempt-0-1.json")).read_text())
        self.assertIsNone(attempt["workerStarted"])
        self.assertIsNone(attempt["actualExit"])
        self.assertIsNone(attempt["lifecycle"])
        self.assertIsNone(attempt["loadRatioAfter"])
        self.assertIsNone(attempt["hostLoad"]["intervalDuringSeconds"])

    def test_worker_start_is_true_when_timeout_lifecycle_records_pid(self) -> None:
        def timeout_after_spawn(
            args: Sequence[str], *, log_directory: Path,
            lifecycle_sink: Callable[[Path], None] | None = None, **_kwargs: object,
        ) -> None:
            lifecycle = log_directory / "worker-timeout.json"
            lifecycle.parent.mkdir(parents=True, exist_ok=True)
            lifecycle.write_text(json.dumps({"identity": {"pid": 4242}, "exitCode": -15}))
            if lifecycle_sink is not None:
                lifecycle_sink(lifecycle)
            raise subprocess.TimeoutExpired(args, 60)

        with patch("html_production_worker_observation.await_quiet", return_value=host_load.Probe(0.1, 1.0, 1.0, 0, cpu_times(10.0, 90.0))), \
             patch.object(host_load, "finish", return_value=(0.1, 1.0, cpu_times(10.0, 90.0))), \
             patch("html_production_worker_observation._measurement_command", side_effect=timeout_after_spawn):
            with self.assertRaises(subprocess.TimeoutExpired):
                producer.collect_worker_sample(
                    self.build, 0, self.fixture, self.root / "reports.json", self.plan,
                    800, 600, 1, self.root, {"PATH": os.environ.get("PATH", "")},
                    self.logs, self.attempts,
                )
        attempt = json.loads(next(self.attempts.glob("attempt-0-1.json")).read_text())
        self.assertIs(attempt["workerStarted"], True)
        self.assertIsNone(attempt["actualExit"])
        self.assertEqual(attempt["loadRatioAfter"], 0.1)
