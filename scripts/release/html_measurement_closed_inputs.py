from __future__ import annotations

from typing import cast
from unittest.mock import Mock, patch

import html_performance_host_load_validation as load_validation
import produce_html_performance_evidence as producer
import produce_html_performance_evidence as typed_producer
import verify_html_performance_evidence as gate
from html_measurement_fixture_batch import BatchFixture


class ClosedInputsTest(BatchFixture):
    def test_closed_batch_rechecks_current_source_before_return(self) -> None:
        batch, _ = self.create_batch(complete_ids=("case-a",))
        with patch.object(gate, "current_source", side_effect=[{}, {"changed": ("a", 1)}]) as source, \
             patch.object(gate, "validate_expected_builds", return_value={}), \
             patch.object(gate, "validate_attempt"), \
             patch.object(gate, "committed_records", return_value={}), \
             patch.object(load_validation, "verify_catalog_host_load"):
            with self.assertRaisesRegex(ValueError, "source changed during batch validation"):
                producer.load_closed_batch(batch, self.root)
        self.assertEqual(source.call_count, 2)

    def test_closed_batch_source_recheck_propagates_dirty_and_exceptions(self) -> None:
        for failure in (ValueError("dirty or untracked"), OSError("source unavailable")):
            with self.subTest(failure=type(failure).__name__):
                batch, _ = self.create_batch(complete_ids=("case-a",))
                with patch.object(gate, "current_source", side_effect=[{}, failure]), \
                     patch.object(gate, "validate_expected_builds", return_value={}), \
                     patch.object(gate, "validate_attempt"), \
                     patch.object(gate, "committed_records", return_value={}), \
                     patch.object(load_validation, "verify_catalog_host_load"):
                    with self.assertRaises(type(failure)):
                        producer.load_closed_batch(batch, self.root)

    def test_empty_closed_batch_does_not_create_shared_source(self) -> None:
        batch, _ = self.create_batch(condition_ids=())
        with patch.object(gate, "current_source") as source:
            _, _, attempts = producer.load_closed_batch(batch, self.root)
        self.assertEqual(attempts, [])
        source.assert_not_called()

    def test_invalid_host_load_rejects_closed_and_partial_batch(self) -> None:
        batch, bundle_path = self.create_batch(complete_ids=("case-a",))
        bundle = gate.Bundle(bundle_path)
        attempts = cast(list[dict[str, typed_producer.FilePin]],
                        gate._objects(bundle.manifest.get("attempts"), "fixture attempts"))
        seal = Mock()
        with patch.object(gate, "current_source", return_value={}), \
             patch.object(gate, "validate_expected_builds", return_value={}), \
             patch.object(gate, "validate_attempt"), \
             patch.object(gate, "committed_records", return_value={}), \
             patch.object(load_validation, "verify_catalog_host_load",
                          side_effect=ValueError("invalid host load")):
            with self.assertRaisesRegex(ValueError, "invalid host load"):
                producer.load_closed_batch(batch, self.root)
            with self.assertRaisesRegex(ValueError, "invalid host load"):
                producer._verify_and_seal_catalog_batch(
                    bundle_path, self.root, attempts, ("case-a",), formal_ready=False,
                    diagnostic=False, batch_failure=None, seal=seal, summary={}, git_query=None,
                )
        seal.assert_not_called()
