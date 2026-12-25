from __future__ import annotations

import os
import subprocess
import threading
from unittest.mock import patch

import html_performance_host_load as host_load
import produce_html_performance_evidence as producer
import verify_html_performance_evidence as gate
from html_measurement_fixture_worker_condition import ConditionFixture
from html_performance_host_load_test_support import cpu_times


class FixedReferenceTest(ConditionFixture):
    def test_observation_overlap_keeps_all_25_workers_serial_and_rejects_a_busy_attempt(self) -> None:
        candidate, binary, snapshot, arms, expected, row = self._condition_case()
        observed: list[int] = []

        def start() -> host_load.Probe:
            return host_load.Probe(0.1, 1.0, 100.0, threading.get_ident(), cpu_times(10.0, 90.0))

        def finish(probe: host_load.Probe) -> tuple[float, float, dict[str, float]]:
            self.assertEqual(probe.thread_id, threading.get_ident())
            observed.append(probe.thread_id)
            if len(observed) == 1:
                return 0.31, 1.0, cpu_times(31.0, 69.0)
            return 0.1, 1.0, cpu_times(10.0, 90.0)

        with (patch("time.monotonic", return_value=100.0),
              patch.object(host_load, "start", side_effect=start) as prime,
              patch.object(host_load, "finish", side_effect=finish),
              patch("html_production_worker_observation._measurement_command",
                    side_effect=self.command_result(closed=True)) as run):
            result = producer._collect_condition_worker_pairs(
                folder=self.root / "overlap", row=row, expected=expected,
                fixture=self.fixture, plan_path=self.plan, width=800, height=600,
                viewport=self.viewport, builds={"candidate": candidate},
                binaries={"candidate": binary}, arms=arms, root=self.root,
                lifecycle=self.logs, lock=self.plan, snapshot=snapshot,
                environment_sha="e" * 64, frozen_reference_candidate=True, overlap_observations=True,
            )
        self.assertEqual([int(c.args[0][2]) for c in run.call_args_list], [0] + list(range(5)) * 5)
        self.assertEqual(prime.call_count, 27)
        self.assertEqual(len(observed), 26)
        self.assertEqual(result.actual_phase_records, 150)
        self.assertEqual(len(result.worker_attempt_pins), 26)
        self.assertFalse(result.failures)

    def test_fixed_reference_runs_only_the_candidate_workers(self) -> None:
        candidate, binary, snapshot, arms, expected, row = self._condition_case()
        payload = self._worker_report_sample(expected)
        with patch("html_production_pairs.collect_worker_sample", return_value=(
            payload, {"before": 0.0, "after": 0.0}, [],
        )) as collect:
            result = producer._collect_condition_worker_pairs(
                folder=self.root / "candidate", row=row, expected=expected,
                fixture=self.fixture, plan_path=self.plan, width=800, height=600,
                viewport=self.viewport, builds={"candidate": candidate},
                binaries={"candidate": binary}, arms=arms, root=self.root,
                lifecycle=self.logs, lock=self.plan, snapshot=snapshot,
                environment_sha="e" * 64, frozen_reference_candidate=True,
            )
        self.assertEqual(collect.call_count, 25)
        self.assertEqual(result.actual_phase_records, 150)
        self.assertEqual([record["arm"] for record in result.order], ["candidate"] * 5)

    def test_same_binary_control_rejects_different_workers_before_collection(self) -> None:
        candidate, binary, snapshot, arms, expected, row = self._condition_case()
        with (patch("html_production_pairs.collect_worker_sample") as collect,
              self.assertRaisesRegex(ValueError, "same-binary diagnostic workers differ")):
            producer._collect_condition_worker_pairs(
                folder=self.root / "control", row=row, expected=expected,
                fixture=self.fixture, plan_path=self.plan, width=800, height=600,
                viewport=self.viewport, builds={"baseline": self.build, "candidate": candidate},
                binaries={"baseline": self.binary, "candidate": binary}, arms=arms,
                root=self.root, lifecycle=self.logs, lock=self.plan, snapshot=snapshot,
                environment_sha="e" * 64, same_binary_control=True,
            )
        collect.assert_not_called()

    def test_partial_baseline_failure_keeps_successful_samples_and_attempts(self) -> None:
        failures: list[gate.JsonObject] = []
        samples: list[gate.JsonObject] = []
        loads: list[dict[str, float]] = []
        attempts: list[gate.JsonObject] = []
        commands = iter([self.command_result(), self.command_result(),
                         self.command_result(returncode=7, closed=True)])

        def run_command(*args: object, **kwargs: object) -> subprocess.CompletedProcess[bytes]:
            return next(commands)(*args, **kwargs)

        with patch("html_production_worker_observation.await_quiet", return_value=host_load.Probe(0.1, 1.0, 1.0, 0, cpu_times(10.0, 90.0))), \
             patch.object(host_load, "finish", return_value=(0.1, 1.0, cpu_times(10.0, 90.0))), \
             patch("html_production_worker_observation._measurement_command", side_effect=run_command):
            for sample in range(3):
                try:
                    payload, sample_load, sample_attempts = producer.collect_worker_sample(
                        self.build, sample, self.fixture, self.root / "reports.json", self.plan,
                        800, 600, 1, self.root, {"PATH": os.environ.get("PATH", "")},
                        self.logs, self.attempts, failures.extend,
                    )
                except subprocess.CalledProcessError as error:
                    self.assertFalse(producer._worker_failure_can_continue(
                        "baseline", failures, error, self._known_navigation_expected()))
                    attempts.extend(failures)
                    break
                samples.append(payload)
                loads.append(sample_load)
                attempts.extend(sample_attempts)
        self.assertEqual([sample["sample"] for sample in samples], [0, 1])
        self.assertEqual(len(loads), 2)
        self.assertEqual(len(attempts), 3)
        self.assertEqual(attempts[-1]["actualExit"], 7)
