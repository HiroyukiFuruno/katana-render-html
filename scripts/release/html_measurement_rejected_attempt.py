from __future__ import annotations

import json
from typing import cast
from unittest.mock import patch

import produce_html_performance_evidence as producer
import produce_html_performance_evidence as typed_producer
import verify_html_performance_evidence as gate
from html_measurement_fixture_batch import BatchFixture


class RejectedAttemptTest(BatchFixture):
    def test_batch_reader_rejects_source_drift_and_edited_pin(self) -> None:
        batch, _ = self.create_batch()
        (batch / "source-before.json").write_bytes(b'{"changed":true}')
        with patch.object(gate, "validate_attempt"):
            with self.assertRaises((ValueError, KeyError)):
                producer.load_closed_batch(batch, self.root)

    def test_batch_reader_rejects_duplicate_missing_or_reordered_ids(self) -> None:
        for ids in (("case-a", "case-a"), ("case-a",), ("case-b", "case-a")):
            with self.subTest(ids=ids):
                batch, _ = self.create_batch()
                receipt_path = batch / "batch-receipt.json"
                receipt = json.loads(receipt_path.read_text())
                receipt["conditionIds"] = list(ids)
                receipt_path.write_bytes(producer.encoded(receipt))
                with patch.object(gate, "validate_attempt"):
                    with self.assertRaises((ValueError, KeyError)):
                        producer.load_closed_batch(batch, self.root)

    def test_partial_zero_sample_is_rejected_by_existing_attempt_validator(self) -> None:
        batch, _ = self.create_batch(complete_ids=("case-a",))
        with patch.object(gate, "current_source", return_value={}), \
             patch.object(gate, "validate_expected_builds", return_value={"baseline": {}, "candidate": {}}), \
             patch.object(gate, "validate_attempt", side_effect=ValueError("zero samples")):
            with self.assertRaisesRegex(ValueError, "zero samples"):
                producer.load_closed_batch(batch, self.root)

    def test_policy_false_never_promotes_batch_or_fishes_missing_conditions(self) -> None:
        batch, _ = self.create_batch(policy_accepted=False)
        receipt = gate.read_json(batch / "batch-receipt.json")
        self.assertIs(receipt["policyAccepted"], False)
        self.assertIs(receipt["formalAccepted"], False)
        rows: list[gate.JsonObject] = [
            {"condition_id": value} for value in ("a", "b", "c")
        ]
        selected = producer._select_batch_rows(rows, {"a"}, 1)
        self.assertEqual([row["condition_id"] for row in selected], ["b"])
        self.assertFalse(producer._batch_formal_acceptance(["a"] * 84, ["a"] * 84, False))

    def test_complete_condition_policy_uses_canonical_measurement_helper(self) -> None:
        expected = cast(typed_producer.ExpectedPerformance, {})
        canonical: gate.JsonObject = {
            "version": "paired-wilcoxon-family-v1", "policyPass": True,
        }
        with patch.object(gate, "evaluate_measurement_policy",
                          return_value=canonical) as evaluate:
            result = producer._condition_measurement_policy(
                [self.root / "baseline-0.json"], expected, [], 300,
            )
        self.assertIs(result, canonical)
        evaluate.assert_called_once_with(
            [self.root / "baseline-0.json"], expected,
        )
