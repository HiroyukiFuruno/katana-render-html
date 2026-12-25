from __future__ import annotations

from typing import cast
from unittest.mock import patch

import produce_html_performance_evidence as producer
import produce_html_performance_evidence as typed_producer
import verify_html_performance_evidence as gate
from html_measurement_fixture_batch import BatchFixture


class ComparisonTest(BatchFixture):
    def test_incomplete_condition_policy_does_not_fabricate_canonical_statistics(self) -> None:
        expected = cast(typed_producer.ExpectedPerformance, {})
        failure: gate.JsonObject = {"status": "incomplete"}
        with patch.object(gate, "evaluate_measurement_policy") as evaluate:
            result = producer._condition_measurement_policy(
                [], expected, [failure], 12,
            )
        self.assertIs(result["policyPass"], False)
        self.assertEqual(result["phaseRecords"], 12)
        self.assertEqual(result["nullDifference"], 0)
        self.assertNotIn("deltaThreshold", result)
        self.assertNotIn("statistics", result)
        evaluate.assert_not_called()

    def test_complete_failing_comparison_remains_paired_and_unaccepted(self) -> None:
        policy: gate.JsonObject = {"version": "paired-wilcoxon-family-v1", "policyPass": False,
                                   "tests": {"phase": {"peak_rss_bytes": {"detectedBad": True}}}}
        with patch.object(gate, "evaluate_measurement_policy", return_value=policy):
            measured = producer._condition_measurement_policy(
                [self.root / "baseline-0.json"], cast(typed_producer.ExpectedPerformance, {}), [], 300,
            )
        result = producer._condition_result(measured)
        self.assertEqual(result["comparisonStatus"], "paired")
        self.assertIs(result["policy"], policy)
        self.assertIs(result["formalAccepted"], False)
        self.assertIs(result["performanceAccepted"], False)
        self.assertFalse(producer._batch_policy_accepted(None, [result], True))
        for status in ("incomplete", "nonComparable"):
            with self.subTest(status=status):
                self.assertEqual(producer._condition_result({"status": status, "policyPass": False})
                                 ["comparisonStatus"], status)

    def test_known_fragment_failure_requires_exact_skipped_baseline_sequence(self) -> None:
        condition_id, fragment = next(iter(gate.NON_COMPARABLE_BASELINE_FRAGMENT_FAILURES.items()))
        first: gate.JsonObject = {
            "status": "nonComparable",
            "reason": "known baseline fragment navigation refusal",
            "conditionId": condition_id, "fragment": fragment,
            "sample": 0, "attempt": 1, "actualExit": 1,
            "errorType": "CalledProcessError",
        }
        failures: list[gate.JsonObject] = [first]
        failures.extend({
            "status": "missing",
            "reason": "baseline skipped after known fragment refusal",
            "afterFailure": first,
        } for _ in range(4))
        self.assertTrue(producer._known_fragment_failure_sequence(
            failures, condition_id, fragment,
        ))
        self.assertFalse(producer._known_fragment_failure_sequence(
            failures[:-1], condition_id, fragment,
        ))
        self.assertFalse(producer._known_fragment_failure_sequence(
            failures, condition_id, "#other",
        ))

    def test_budgeted_batch_can_resume_full_acceptance_but_policy_failure_cannot_clear(self) -> None:
        accepted: gate.JsonObject = {"comparisonStatus": "paired",
                                     "policy": {"policyPass": True}}
        failed: gate.JsonObject = {"comparisonStatus": "paired",
                                   "policy": {"policyPass": False}}
        self.assertTrue(producer._batch_policy_accepted(
            producer.BatchBudgetExhausted("bounded"), [accepted], True))
        self.assertFalse(producer._batch_formal_acceptance(["case-a"], ["case-a"], True))
        self.assertTrue(producer._batch_policy_accepted(None, [accepted] * 84, True))
        self.assertTrue(producer._batch_policy_accepted(
            None, [accepted] * 72 + self._non_comparable_results(), True))
        self.assertFalse(producer._batch_formal_acceptance(["case-a"] * 84,
                                                           ["case-a"] * 84, False))
        self.assertFalse(producer._batch_policy_accepted(None, [failed], True))
        self.assertFalse(producer._batch_policy_accepted(
            producer.BatchBudgetExhausted("bounded"), [accepted], False))
