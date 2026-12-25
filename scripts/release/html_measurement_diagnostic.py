from __future__ import annotations

from collections.abc import Mapping
from typing import cast
from unittest.mock import patch

import html_performance_host_load_validation as load_validation
import produce_html_performance_evidence as producer
import produce_html_performance_evidence as typed_producer
import verify_html_performance_evidence as gate
from html_measurement_fixture_batch import BatchFixture


class DiagnosticTest(BatchFixture):
    def test_catalog_diagnostic_verifies_unaccepted_result_before_sealing(self) -> None:
        events: list[str] = []
        unaccepted: gate.JsonObject = {"htmlStage90": {"acceptance": False}}

        def verify(*_args: object, **_kwargs: object) -> gate.JsonObject:
            events.append("diagnostic")
            return unaccepted

        def seal() -> typed_producer.FilePin:
            events.append("seal")
            html_stage90 = gate._object(unaccepted["htmlStage90"], "HTML84 diagnostic result")
            self.assertIs(html_stage90["acceptance"], False)
            return producer.write_exclusive(
                self.root / "diagnostic-seal-fixture-marker.json", {"fixtureOnly": True},
            )

        with patch.object(gate, "_verify_catalog_diagnostic", side_effect=verify) as diagnostic_verify, \
             patch.object(gate, "verify") as formal_verify, \
             patch.object(gate, "validate_attempt") as validate:
            producer._verify_and_seal_catalog_batch(
                self.root / "bundle", self.root, (), ("case-a",),
                formal_ready=True, diagnostic=True, batch_failure=None,
                seal=seal, summary={"formalAccepted": False}, git_query=None,
            )

        self.assertEqual(events, ["diagnostic", "seal"])
        diagnostic_verify.assert_called_once_with(
            self.root / "bundle", self.root, git_query=None,
        )
        formal_verify.assert_not_called()
        validate.assert_not_called()

    def test_partial_catalog_failure_validates_complete_prefix_then_seals_and_raises(self) -> None:
        batch, bundle_path = self.create_batch(
            condition_ids=("case-a", "case-b", "case-c"), complete_ids=(),
            policy_accepted=False, seal_receipt=False,
        )
        bundle = gate.Bundle(bundle_path)
        attempts = cast(list[dict[str, typed_producer.FilePin]],
                        gate._objects(bundle.manifest.get("attempts"), "fixture attempts"))
        pins: dict[str, typed_producer.FilePin] = {
            name: {"path": str((batch / name).resolve()), "sha256": gate.sha256(batch / name)}
            for name in ("source-before.json", "source-end.json",
                         "context-before.json", "context-end.json")
        }
        events: list[str] = []

        def seal() -> typed_producer.FilePin:
            events.append("seal")
            return producer.write_batch_receipt(
                batch, head="a" * 40, source_before=pins["source-before.json"],
                source_end=pins["source-end.json"], context_before=pins["context-before.json"],
                context_end=pins["context-end.json"], build_artifacts={}, build_pins=[],
                condition_ids=("case-a", "case-b", "case-c"), complete_condition_ids=("case-a", "case-b"),
                policy_accepted=False, attempts=attempts, bundle=bundle_path,
            )

        failure = RuntimeError("worker failed after a completed prefix")

        def validate_builds(*_args: object, **_kwargs: object) -> Mapping[str, gate.JsonObject]:
            events.append("build")
            return {}

        def validate_attempt(*_args: object, **_kwargs: object) -> None:
            events.append("attempt")

        with patch.object(gate, "validate_expected_builds",
                          side_effect=validate_builds) as builds, \
             patch.object(gate, "current_source", return_value={}) as source, \
             patch.object(gate, "validate_attempt",
                          side_effect=validate_attempt) as validate, \
             patch.object(gate, "committed_records", return_value={}) as records, \
             patch.object(load_validation, "verify_catalog_host_load",
                          side_effect=lambda *_args: events.append("host-load")) as host_load_check, \
             patch("builtins.print"):
            with self.assertRaises(RuntimeError) as raised:
                producer._verify_and_seal_catalog_batch(
                    bundle_path, self.root, attempts, ("case-a", "case-b"),
                    formal_ready=False, diagnostic=False, batch_failure=failure,
                    seal=seal, summary={"formalAccepted": False}, git_query=None,
                )

        self.assertIs(raised.exception, failure)
        self.assertEqual(events, ["build", "attempt", "attempt", "host-load", "seal"])
        builds.assert_called_once()
        self.assertEqual(validate.call_count, 2)
        self.assertEqual(source.call_count, 2)
        shared = validate.call_args_list[0].kwargs["shared_source"]
        self.assertIsInstance(shared, gate.SharedCurrentSource)
        self.assertIs(validate.call_args_list[1].kwargs["shared_source"], shared)
        records.assert_called_once_with(self.root, "a" * 40, git_query=None)
        self.assertEqual(host_load_check.call_args.args[1], attempts[:2])
        receipt = gate.read_json(batch / "batch-receipt.json")
        self.assertEqual(receipt["conditionIds"], ["case-a", "case-b", "case-c"])
        self.assertEqual(receipt["completeConditionIds"], ["case-a", "case-b"])
        self.assertIs(receipt["formalAccepted"], False)
