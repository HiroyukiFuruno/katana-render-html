from __future__ import annotations

import time
from unittest.mock import patch

import html_performance_host_load as host_load
import produce_html_performance_evidence as producer
import verify_html_performance_evidence as gate
from html_measurement_fixture_batch import BatchFixture
from html_performance_host_load_test_support import cpu_times


class AcceptanceTest(BatchFixture):
    def test_exact_known_noncomparable_set_keeps_candidate_operations_accepted(self) -> None:
        paired: list[gate.JsonObject] = [
            {"comparisonStatus": "paired", "policy": {"policyPass": True}}
            for _ in range(72)
        ]
        non_comparable = self._non_comparable_results()
        self.assertTrue(producer._batch_policy_accepted(None, paired + non_comparable, True))
        self.assertTrue(producer._batch_policy_accepted(None, paired + non_comparable[:-1], True))
        complete_ids = [f"condition-{index}" for index in range(84)]
        self.assertFalse(producer._batch_formal_acceptance(
            complete_ids[:-1], complete_ids, True))

    def test_old_run_without_new_receipt_is_not_a_resumable_batch(self) -> None:
        with patch.object(gate, "validate_attempt"):
            with self.assertRaises(FileNotFoundError):
                producer.load_closed_batch(self.root / "r3242", self.root)

    def test_formal_verification_is_reserved_for_the_complete_84_union(self) -> None:
        ids = [f"condition-{index}" for index in range(84)]
        self.assertTrue(producer._batch_formal_acceptance(ids, ids, True))
        self.assertFalse(producer._batch_formal_acceptance(ids[:-1], ids[:-1], True))

    def test_expired_batch_deadline_stops_before_starting_a_worker(self) -> None:
        binary = self.root / "worker"
        binary.write_bytes(b"worker")
        build = producer.ArmBuildResult([], binary, gate.sha256(binary), {}, [])
        with patch.object(time, "monotonic", return_value=2.0), \
             patch.object(host_load, "finish", return_value=(0.1, 1.0, cpu_times(10.0, 90.0))), \
             patch("html_production_select_reference._measurement_command") as command:
            with self.assertRaises(producer.BatchBudgetExhausted):
                producer.observe_worker_attempt(
                    build, 0, 1, self.root / "fixture.html", self.root / "report.json",
                    self.root / "plan.json", 800, 600, 1, self.root, {}, self.root,
                    batch_deadline=1.0,
                )
        command.assert_not_called()
