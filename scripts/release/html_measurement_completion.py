from __future__ import annotations

from pathlib import Path
from typing import cast
from unittest.mock import Mock

import produce_html_performance_evidence as producer
import produce_html_performance_evidence as typed_producer
import verify_html_performance_evidence as gate
from html_measurement_fixture_batch import BatchFixture


class CompletionTest(BatchFixture):
    def test_completed_condition_ids_use_only_the_measured_planned_prefix(self) -> None:
        planned: list[gate.JsonObject] = [
            {"condition_id": "case-a"}, {"condition_id": "case-b"},
        ]
        measured: list[tuple[Path, typed_producer.ExpectedPerformance,
                             gate.JsonObject, typed_producer.FilePin]] = [
            (self.root, cast(typed_producer.ExpectedPerformance, {}),
             {"comparisonStatus": "paired", "policy": {"policyPass": True}},
             cast(typed_producer.FilePin, {})),
        ]
        self.assertEqual(producer._completed_batch_ids([], planned, planned[:1], measured),
                         ["case-a"])
        with self.assertRaisesRegex(ValueError, "planned prefix"):
            producer._completed_batch_ids([], planned, planned[1:], measured)
        self.assertEqual(producer._completed_batch_ids(
            [], planned, planned[1:], measured, host_load_skipped_ids=frozenset({"case-a"}),
        ), ["case-b"])
        with self.assertRaisesRegex(ValueError, "not a planned prefix"):
            producer._completed_batch_ids(
                [], planned, planned[:1], measured, host_load_skipped_ids=frozenset({"case-a"}),
            )
        with self.assertRaisesRegex(ValueError, "skipped rows were not planned"):
            producer._completed_batch_ids(
                [], planned, planned[:1], measured, host_load_skipped_ids=frozenset({"other"}),
            )

    def test_reassessment_candidates_require_complete_measurement_and_retention(self) -> None:
        attempts = [cast(dict[str, typed_producer.FilePin], {"expected": {"path": str(index)},
                                                           "result": {"path": str(index)}})
                    for index in range(7)]
        rows: list[tuple[gate.JsonObject, gate.JsonObject]] = [
            ({"memoryRetentionRef": {}}, {"memoryPolicy": {}, "comparisonStatus": "paired",
                                          "policy": {"phaseRecords": 300}}),
            ({"memoryRetentionRef": {}}, {"memoryPolicy": {}, "comparisonStatus": "nonComparable",
                                          "policy": {"phaseRecords": 150}}),
            ({"memoryRetentionRef": {}}, {"memoryPolicy": {}, "comparisonStatus": "fixedReference",
                                          "policy": {"phaseRecords": 150}}),
            ({"memoryRetentionRef": {}}, {"memoryPolicy": {}, "comparisonStatus": "fixedReference",
                                          "policy": {"phaseRecords": 300}}),
            ({}, {"memoryPolicy": {}, "comparisonStatus": "paired", "policy": {"phaseRecords": 300}}),
            ({"memoryRetentionRef": {}}, {"memoryPolicy": {}, "comparisonStatus": "paired",
                                          "policy": {"phaseRecords": 299}}),
            ({"memoryRetentionRef": {}}, {"memoryPolicy": {}, "comparisonStatus": "paired",
                                          "policy": {"phaseRecords": 300}, "failure": "worker"}),
        ]
        bundle = Mock(spec=gate.Bundle)
        values = iter(value for pair in rows for value in pair)
        bundle.json.side_effect = lambda _ref: next(values)
        self.assertEqual(producer._reassessment_candidates(bundle, attempts), attempts[:3])

    def test_completed_ids_only_include_accepted_measurements(self) -> None:
        non_comparable = self._non_comparable_results()[0]
        condition_id = gate._text(gate._object(non_comparable["policy"], "policy")["conditionId"], "id")
        rows: list[gate.JsonObject] = [{"condition_id": name}
            for name in ("pass", "fail", condition_id, "invalid", "bad-policy-status")]
        values: list[gate.JsonObject] = [
            {"comparisonStatus": "paired", "policy": {"policyPass": True}},
            {"comparisonStatus": "paired", "policy": {"policyPass": False}},
            non_comparable,
            {"comparisonStatus": "unknown", "policy": {"policyPass": True}},
            {"comparisonStatus": "paired", "policy": {"policyPass": True, "status": "unknown"}},
        ]
        measured = [(self.root, cast(typed_producer.ExpectedPerformance, {}), value,
                     cast(typed_producer.FilePin, {})) for value in values]
        self.assertEqual(producer._completed_batch_ids([], rows, rows, measured),
                         ["pass", condition_id])

    def test_summary_counts_actual_phase_records_and_rejects_invalid_values(self) -> None:
        def result(records: object) -> tuple[Path, typed_producer.ExpectedPerformance,
                                             gate.JsonObject, typed_producer.FilePin]:
            return (self.root, cast(typed_producer.ExpectedPerformance, {}),
                    {"policy": {"phaseRecords": records}},
                    cast(typed_producer.FilePin, {}))

        self.assertEqual(producer._measured_phase_record_count([
            result(300), result(150),
        ]), 450)
        saved: list[gate.JsonObject] = [
            {"policy": {"phaseRecords": 300}} for _ in range(72)
        ]
        saved.extend({"policy": {"phaseRecords": 150}} for _ in range(12))
        self.assertEqual(producer._saved_phase_record_count(saved), 23_400)
        for invalid in (None, -1, True):
            with self.subTest(invalid=invalid):
                with self.assertRaises(ValueError):
                    producer._measured_phase_record_count([result(invalid)])
