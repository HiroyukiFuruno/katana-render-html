from __future__ import annotations

from collections.abc import Callable
from pathlib import Path
from typing import cast

import produce_html_performance_evidence as producer
import produce_html_performance_evidence as typed_producer
import verify_html_performance_evidence as gate
from html_measurement_fixture_batch import BatchFixture


class FailedReceiptFixture(BatchFixture):
    def failed_batch_fixture(
        self,
    ) -> tuple[Path, Callable[[], typed_producer.FilePin], typed_producer.FilePin]:
        batch, bundle_path = self.create_batch(
            condition_ids=("case-a",), complete_ids=(), policy_accepted=False,
            seal_receipt=False,
        )
        bundle = gate.Bundle(bundle_path)
        attempts = cast(list[dict[str, typed_producer.FilePin]],
                        gate._objects(bundle.manifest.get("attempts"), "fixture attempts"))
        pins: dict[str, typed_producer.FilePin] = {name: {
            "path": str((batch / name).resolve()), "sha256": gate.sha256(batch / name),
        } for name in (
                           "source-before.json", "source-end.json",
                           "context-before.json", "context-end.json",
                       )}

        def seal() -> typed_producer.FilePin:
            return producer.write_batch_receipt(
                batch, head="a" * 40, source_before=pins["source-before.json"],
                source_end=pins["source-end.json"],
                context_before=pins["context-before.json"],
                context_end=pins["context-end.json"], build_artifacts={}, build_pins=[],
                condition_ids=("case-a",), complete_condition_ids=(),
                policy_accepted=False, attempts=attempts, bundle=bundle_path,
            )
        return batch, seal, pins["context-end.json"]

    def _negative_receipt_fixture(
        self,
    ) -> tuple[Path, Path, list[dict[str, typed_producer.FilePin]], Callable[[], typed_producer.FilePin]]:
        batch, bundle_path = self.create_batch(
            condition_ids=("case-a", "case-b"), complete_ids=(),
            policy_accepted=False, seal_receipt=False)
        bundle = gate.Bundle(bundle_path)
        attempts = cast(list[dict[str, typed_producer.FilePin]],
                        gate._objects(bundle.manifest["attempts"], "attempts"))
        pins: dict[str, typed_producer.FilePin] = {
            name: {"path": str((batch / name).resolve()), "sha256": gate.sha256(batch / name)}
            for name in ("source-before.json", "source-end.json",
                         "context-before.json", "context-end.json")
        }
        def seal_failure() -> typed_producer.FilePin:
            return producer.write_batch_receipt(
                batch, head="a" * 40, source_before=pins["source-before.json"],
                source_end=pins["source-end.json"], context_before=pins["context-before.json"],
                context_end=pins["context-end.json"], build_artifacts={}, build_pins=[],
                condition_ids=("case-a", "case-b"), complete_condition_ids=(),
                policy_accepted=False, attempts=attempts, bundle=bundle_path)
        return batch, bundle_path, attempts, seal_failure

    def _assert_negative_receipt(
        self, batch: Path, attempts: list[dict[str, typed_producer.FilePin]],
    ) -> None:
        receipt = gate.read_json(batch / "batch-receipt.json")
        self.assertEqual(receipt["completeConditionIds"], [])
        self.assertEqual(receipt["attempts"], attempts)
        self.assertIs(receipt["policyAccepted"], False)
        self.assertIs(receipt["formalAccepted"], False)
