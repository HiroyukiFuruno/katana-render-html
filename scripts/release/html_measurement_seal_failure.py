from __future__ import annotations

from unittest.mock import Mock, patch

import produce_html_performance_evidence as producer
import verify_html_performance_evidence as gate
from html_measurement_fixture_batch_failed import FailedReceiptFixture


class SealFailureTest(FailedReceiptFixture):
    def test_final_validation_failure_seals_negative_receipt_and_reraises(self) -> None:
        for failure in (ValueError("bad attempt"), KeyboardInterrupt()):
            with self.subTest(failure=type(failure).__name__):
                batch, bundle_path, attempts, failure_seal = self._negative_receipt_fixture()
                normal_seal = Mock()
                with patch.object(gate, "validate_expected_builds", return_value={}), \
                     patch.object(gate, "current_source", return_value={}), \
                     patch.object(gate, "validate_attempt", side_effect=failure):
                    with self.assertRaises(type(failure)) as raised:
                        producer._verify_and_seal_catalog_batch(
                            bundle_path, self.root, attempts, ("case-a",), formal_ready=False,
                            diagnostic=False, batch_failure=None, seal=normal_seal,
                            failure_seal=failure_seal, summary={}, git_query=None)
                self.assertIs(raised.exception, failure)
                normal_seal.assert_not_called()
                self._assert_negative_receipt(batch, attempts)

    def test_summary_failure_seals_negative_receipt_and_reraises(self) -> None:
        for failure in (ValueError("summary failed"), KeyboardInterrupt()):
            with self.subTest(failure=type(failure).__name__):
                batch, _, attempts, failure_seal = self._negative_receipt_fixture()
                def finalize() -> gate.JsonObject:
                    return {"phaseRecords": producer._saved_phase_record_count([])}
                with patch.object(producer, "_saved_phase_record_count", side_effect=failure):
                    with self.assertRaises(type(failure)) as raised:
                        producer._finalize_with_failure_receipt(finalize, failure_seal)
                self.assertIs(raised.exception, failure)
                self._assert_negative_receipt(batch, attempts)

    def test_failure_receipt_error_preserves_original_exception(self) -> None:
        failure = ValueError("validation failed")
        with patch.object(gate, "verify", side_effect=failure):
            with self.assertRaises(ValueError) as raised:
                producer._verify_and_seal_catalog_batch(
                    self.root / "bundle", self.root, (), (), formal_ready=True,
                    diagnostic=False, batch_failure=None, seal=Mock(),
                    failure_seal=Mock(side_effect=OSError("receipt failed")),
                    summary={}, git_query=None)
        self.assertIs(raised.exception, failure)
        self.assertTrue(any("receipt failed" in note for note in failure.__notes__))

    def test_formal_verifier_failure_does_not_seal(self) -> None:
        failure = ValueError("formal verification failed")
        seal = Mock()
        with patch.object(gate, "verify", side_effect=failure) as verify, \
             patch.object(gate, "validate_attempt") as validate:
            with self.assertRaises(ValueError) as raised:
                producer._verify_and_seal_catalog_batch(
                    self.root / "bundle", self.root, (), ("case-a",),
                    formal_ready=True, diagnostic=False, batch_failure=None,
                    seal=seal, summary={}, git_query=None,
                )
        self.assertIs(raised.exception, failure)
        verify.assert_called_once()
        validate.assert_not_called()
        seal.assert_not_called()
