from __future__ import annotations

from typing import cast
from unittest.mock import patch

import produce_html_performance_evidence as producer
import verify_html_performance_evidence as gate
from html_measurement_fixture_worker_condition import ConditionFixture


class WorkerControlsTest(ConditionFixture):
    def test_condition_collection_budget_stops_before_next_worker(self) -> None:
        candidate_build, candidate_binary, snapshot, arms, expected, row = self._condition_case()
        calls = 0

        def collect_sample(*_args: object, **_kwargs: object) -> tuple[
            gate.JsonObject, dict[str, float], list[gate.JsonObject]
        ]:
            nonlocal calls
            calls += 1
            raise producer.BatchBudgetExhausted("expired")

        with patch("html_production_pairs._require_batch_budget", return_value=None), \
             patch("html_production_pairs.collect_worker_sample", side_effect=collect_sample):
            self._assert_collection_raises(
                producer.BatchBudgetExhausted, folder=self.root / "condition",
                candidate=candidate_build, candidate_binary=candidate_binary,
                snapshot=snapshot, arms=arms, expected=expected, row=row,
                batch_deadline=1.0,
            )
        self.assertEqual(calls, 1)

    def test_fixed_epoch_worker_collection_requests_runtime_execution_evidence(self) -> None:
        candidate, binary, snapshot, arms, expected, row = self._condition_case()
        marker = producer.BatchBudgetExhausted("stop after observing worker configuration")
        with patch("html_production_pairs._require_batch_budget"), \
             patch("html_production_pairs.collect_worker_sample", side_effect=marker) as collect:
            with self.assertRaises(producer.BatchBudgetExhausted):
                producer._collect_condition_worker_pairs(
                    folder=self.root / "condition", row=row, expected=expected,
                    fixture=self.fixture, plan_path=self.plan, width=800, height=600,
                    viewport=self.viewport, builds={"baseline": self.build, "candidate": candidate},
                    binaries={"baseline": self.build.binary, "candidate": binary}, arms=arms,
                    root=self.root, lifecycle=self.logs, lock=self.plan, snapshot=snapshot,
                    environment_sha="e" * 64, capture_runtime_execution=True,
                )
        self.assertIs(collect.call_args.kwargs["capture_runtime_execution"], True)

    def test_same_binary_control_records_candidate_identity_for_both_roles(self) -> None:
        candidate, binary, snapshot, arms, expected, row = self._condition_case()
        payload = self._worker_report_sample(expected)
        with patch("html_production_pairs.collect_worker_sample", return_value=(
            payload, {"before": 0.0, "after": 0.0}, [],
        )) as collect:
            result = producer._collect_condition_worker_pairs(
                folder=self.root / "control", row=row, expected=expected,
                fixture=self.fixture, plan_path=self.plan, width=800, height=600,
                viewport=self.viewport, builds={"baseline": candidate, "candidate": candidate},
                binaries={"baseline": binary, "candidate": binary}, arms=arms,
                root=self.root, lifecycle=self.logs, lock=self.plan, snapshot=snapshot,
                environment_sha="e" * 64, same_binary_control=True,
            )
        self.assertEqual(collect.call_count, 50)
        self.assertEqual(result.actual_phase_records, 300)
        self.assertTrue(all(gate.read_json(path)["arm"] == "candidate" for path in result.reports))
        with self.assertRaisesRegex(ValueError, "arm or pair index"):
            gate.evaluate_measurement_policy(result.reports, cast(gate.JsonObject, expected))
