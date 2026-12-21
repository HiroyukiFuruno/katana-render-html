from __future__ import annotations

import produce_html_performance_evidence as producer
import verify_html_performance_evidence as gate
from html_measurement_fixture_batch import BatchFixture


class RetentionTest(BatchFixture):
    def test_v2_retention_policy_controls_batch_acceptance_without_erasing_v1_failure(self) -> None:
        cases: list[tuple[str, gate.JsonObject, bool]] = [
            ("v2 retention may accept a historical RSS-only failure", {
                "comparisonStatus": "paired",
                "policy": {"policyPass": False, "tests": {"peak_rss_bytes": {"detectedBad": True}}},
                "memoryPolicy": {"version": "html-memory-v2", "policyPass": True,
                                 "retention": {"retention_allowed": True}},
            }, True),
            ("time regression remains rejected", {
                "comparisonStatus": "paired", "policy": {
                    "policyPass": False, "tests": {"cold_open": {"detectedBad": True}},
                },
                "memoryPolicy": {"version": "html-memory-v2", "policyPass": False,
                                 "retention": {"retention_allowed": True}},
            }, False),
            ("retention regression is rejected", {
                "comparisonStatus": "paired", "policy": {"policyPass": False},
                "memoryPolicy": {"version": "html-memory-v2", "policyPass": True,
                                 "retention": {"retention_allowed": False}},
            }, False),
            ("unknown memory policy version is rejected", {
                "comparisonStatus": "paired", "policy": {"policyPass": True},
                "memoryPolicy": {"version": "html-memory-unknown", "policyPass": True,
                                 "retention": {"retention_allowed": True}},
            }, False),
            ("v3 memory policy is accepted", {
                "comparisonStatus": "paired", "policy": {"policyPass": True},
                "memoryPolicy": {"version": "html-memory-v3", "policyPass": True,
                                 "retention": {"retention_allowed": True}},
            }, True),
            ("legacy v1 policy failure remains rejected", {
                "comparisonStatus": "paired", "policy": {"policyPass": False},
            }, False),
        ]
        for label, result, expected in cases:
            with self.subTest(case=label):
                self.assertIs(producer._batch_policy_accepted(None, [result], True), expected)
        malformed_results: list[tuple[str, gate.JsonObject, str]] = [
            ("missing retention evidence", {
                "comparisonStatus": "paired", "policy": {"policyPass": True},
                "memoryPolicy": {"version": "html-memory-v2", "policyPass": True},
            }, "retention policy"),
        ]
        for label, result, message in malformed_results:
            with self.subTest(case=label), self.assertRaisesRegex(ValueError, message):
                producer._batch_policy_accepted(None, [result], True)
