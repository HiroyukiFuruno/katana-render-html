from __future__ import annotations

import copy
import os
import subprocess
from pathlib import Path
from unittest.mock import patch

import html_performance_host_load as host_load
import produce_html_performance_evidence as producer
import produce_html_performance_evidence as typed_producer
import verify_html_performance_evidence as gate
from html_measurement_fixture_worker import WorkerFixture
from html_performance_host_load_test_support import cpu_times


class WorkerRefusalTest(WorkerFixture):
    def test_closed_baseline_failure_can_continue_without_a_sample(self) -> None:
        failures, error, expected = self._known_navigation_failure()
        self.assertTrue(producer._worker_failure_can_continue("baseline", failures, error,
                                                              expected))
        self.assertEqual(len(failures), 1)
        self.assertIs(failures[0]["accepted"], False)
        self.assertEqual(failures[0]["actualExit"], 1)

    def test_incomplete_baseline_failure_is_not_treated_as_candidate_success(self) -> None:
        failures, error, expected = self._known_navigation_failure()
        self.assertFalse(producer._worker_failure_can_continue("candidate", failures, error,
                                                               expected))

    def test_only_exact_fragment_refusal_is_noncomparable(self) -> None:
        failures, error, expected = self._known_navigation_failure()
        wrong_fragment = copy.copy(error)
        wrong_fragment.stderr = b'navigation is not allowed: #other\n'
        self.assertFalse(producer._worker_failure_can_continue(
            "baseline", failures, wrong_fragment, expected,
        ))
        wrong_condition = copy.deepcopy(expected)
        wrong_condition["catalogCondition"]["condition_id"] = (
            "navigation/top/other@1"
        )
        self.assertFalse(producer._worker_failure_can_continue(
            "baseline", failures, error, wrong_condition,
        ))

    def test_closed_baseline_failure_keeps_attempt_pin_for_transport(self) -> None:
        failures: list[gate.JsonObject] = []
        with patch("html_production_worker_observation.await_quiet", return_value=host_load.Probe(0.1, 1.0, 1.0, 0, cpu_times(10.0, 90.0))), \
             patch.object(host_load, "finish", return_value=(0.1, 1.0, cpu_times(10.0, 90.0))), \
             patch("html_production_worker_observation._measurement_command",
                          side_effect=self.command_result(returncode=7, closed=True)):
            with self.assertRaises(subprocess.CalledProcessError):
                producer.collect_worker_sample(
                    self.build, 0, self.fixture, self.root / "reports.json", self.plan, 800, 600, 1,
                    self.root, {"PATH": os.environ.get("PATH", "")}, self.logs, self.attempts,
                    failures.extend,
                )
        pins: list[typed_producer.FilePin] = []
        producer._append_worker_attempt_pins(pins, failures)
        self.assertEqual(len(pins), 1)
        self.assertTrue(Path(pins[0]["path"]).is_file())

    def test_baseline_failure_with_unknown_closure_fails_closed(self) -> None:
        failures, error, expected = self._known_navigation_failure(closed=False)
        self.assertFalse(producer._worker_failure_can_continue("baseline", failures, error,
                                                               expected))

    def test_signal_terminated_baseline_failure_fails_closed(self) -> None:
        failures, error = self._collect_failed_worker_sample(returncode=-15, closed=True)
        self.assertFalse(producer._worker_failure_can_continue("baseline", failures, error,
                                                               self._known_navigation_expected()))
