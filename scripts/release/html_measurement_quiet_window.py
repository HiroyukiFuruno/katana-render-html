from __future__ import annotations

import json
import time
from pathlib import Path
from unittest.mock import patch

import html_performance_host_load as host_load
import produce_html_performance_evidence as producer
from html_measurement_fixture_worker import WorkerFixture
from html_performance_host_load_test_support import cpu_times


class QuietWindowTest(WorkerFixture):
    def test_quiet_wait_uses_the_worker_load_limit(self) -> None:
        with patch.object(host_load, "start", side_effect=[host_load.Probe(0.3, 1.0, 1.0, 0, cpu_times(30.0, 70.0)),
                                                            host_load.Probe(0.25, 1.0, 2.0, 0, cpu_times(25.0, 75.0))]), \
             patch.object(time, "sleep") as sleep:
            self.assertEqual(producer.await_quiet().before, producer.MAX_WORKER_LOAD)
        sleep.assert_called_once_with(5)
        self.assertEqual(producer.MAX_WORKER_LOAD, 0.25)

    def test_quiet_window_timeout_is_resumable_host_load_failure(self) -> None:
        busy = host_load.Probe(0.3, 1.0, 1.0, 0, cpu_times(30.0, 70.0))
        with patch.object(host_load, "start", return_value=busy), \
             patch.object(time, "monotonic", side_effect=[0.0, 901.0]), \
             patch.object(time, "sleep") as sleep:
            with self.assertRaisesRegex(producer.WorkerHostLoadExhausted, "quiet load0.25 was not reached"):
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
