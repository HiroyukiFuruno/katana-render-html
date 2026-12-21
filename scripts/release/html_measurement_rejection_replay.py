from __future__ import annotations

from typing import cast
from unittest.mock import Mock, patch

import html_performance_host_load_validation as load_validation
import produce_html_performance_evidence as producer
import produce_html_performance_evidence as typed_producer
import verify_html_performance_evidence as gate
from html_measurement_fixture_batch import BatchFixture


class RejectionReplayTest(BatchFixture):
    def test_v4_resume_keeps_observed_rejected_attempts_without_remeasurement(self) -> None:
        batch, _ = self.create_batch(complete_ids=("case-a",), policy_accepted=False)
        accepted: list[str] = []

        def validate(*_args: object, **kwargs: object) -> None:
            sink = cast(list[bool], kwargs["memory_acceptance_sink"])
            sink.append(not sink_values.pop(0))

        sink_values = [False, True]
        with patch("html_production_closed_batch._reassessment_candidates", side_effect=lambda _bundle, attempts: attempts), \
             patch.object(gate, "current_source", return_value={}), \
             patch.object(gate, "validate_expected_builds", return_value={}), \
             patch.object(gate, "validate_attempt", side_effect=validate), \
             patch.object(gate, "committed_records", return_value={}), \
             patch.object(load_validation, "verify_catalog_host_load"):
            receipt, bundle, attempts = producer.load_closed_batch(
                batch, self.root, memory_policy_version="html-memory-v4",
                accepted_condition_ids_sink=accepted,
            )
        observed = [producer._attempt_condition_id(bundle, attempt) for attempt in attempts]
        self.assertEqual(observed, ["case-a", "case-b"])
        self.assertEqual(accepted, ["case-a"])
        self.assertEqual(producer._select_batch_rows(
            [{"condition_id": value} for value in ("case-a", "case-b", "case-c")],
            set(observed), None), [{"condition_id": "case-c"}])
        self.assertEqual(producer._completed_batch_ids(accepted, [], [], []), ["case-a"])
        self.assertEqual(gate._objects(bundle.manifest["attempts"], "attempts"), attempts)
        self.assertFalse(producer._batch_formal_acceptance(observed, accepted, False))
        self.assertFalse(receipt["policyAccepted"])

    def test_failed_condition_is_remeasured_and_policy_can_recover(self) -> None:
        batch, _ = self.create_batch(complete_ids=("case-a",), policy_accepted=False)
        with patch.object(gate, "current_source", return_value={}), \
             patch.object(gate, "validate_expected_builds", return_value={}), \
             patch.object(gate, "validate_attempt") as validate, \
             patch.object(gate, "committed_records", return_value={}), \
             patch.object(load_validation, "verify_catalog_host_load"):
            receipt, _, attempts = producer.load_closed_batch(batch, self.root)
        self.assertIs(receipt["policyAccepted"], False)
        self.assertEqual(len(attempts), 1)
        validate.assert_called_once()
        rows: list[gate.JsonObject] = [{"condition_id": "case-a"}, {"condition_id": "case-b"}]
        self.assertEqual(producer._select_batch_rows(rows, {"case-a"}, None), [rows[1]])
        paired: gate.JsonObject = {"comparisonStatus": "paired", "policy": {"policyPass": True}}
        self.assertTrue(producer._batch_policy_accepted(None, [paired, paired], True))
        self.assertFalse(producer._batch_policy_accepted(None, [paired, {
            "comparisonStatus": "paired", "policy": {"policyPass": False},
        }], True))
        self.assertFalse(producer._batch_formal_acceptance(["case-a", "case-b"],
                                                           ["case-a", "case-b"], True))

    def test_completed_attempt_still_requires_strict_validation_before_seal(self) -> None:
        batch, bundle_path = self.create_batch(complete_ids=("case-a",))
        receipt = gate.read_json(batch / "batch-receipt.json")
        attempts = cast(list[dict[str, typed_producer.FilePin]], receipt["attempts"])
        seal = Mock()
        with patch.object(gate, "validate_expected_builds", return_value={}), \
             patch.object(gate, "current_source", return_value={}), \
             patch.object(gate, "validate_attempt", side_effect=ValueError("strict failure")) as validate:
            with self.assertRaisesRegex(ValueError, "strict failure"):
                producer._verify_and_seal_catalog_batch(
                    bundle_path, self.root, attempts, ("case-a",), formal_ready=False,
                    diagnostic=False, batch_failure=None, seal=seal, summary={}, git_query=None,
                )
        validate.assert_called_once()
        seal.assert_not_called()

    def test_partial_catalog_rejects_source_drift_before_seal(self) -> None:
        batch, bundle_path = self.create_batch(complete_ids=("case-a",))
        receipt = gate.read_json(batch / "batch-receipt.json")
        attempts = cast(list[dict[str, typed_producer.FilePin]], receipt["attempts"])
        seal = Mock()
        with patch.object(gate, "current_source", side_effect=[{}, {"changed": ("a", 1)}]) as source, \
             patch.object(gate, "validate_expected_builds", return_value={}), \
             patch.object(gate, "validate_attempt"), \
             patch("html_production_verification._verify_completed_host_load"):
            with self.assertRaisesRegex(ValueError, "source changed during batch validation"):
                producer._verify_and_seal_catalog_batch(
                    bundle_path, self.root, attempts, ("case-a",), formal_ready=False,
                    diagnostic=False, batch_failure=None, seal=seal, summary={}, git_query=None,
                )
        self.assertEqual(source.call_count, 2)
        seal.assert_not_called()
