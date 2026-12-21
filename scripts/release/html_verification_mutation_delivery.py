from __future__ import annotations

from pathlib import Path

from html_verification_context import JsonObject, gate
from html_verification_objects import json_array, json_object
from html_verification_pointer_fixture import PointerFixture


class MutationDeliveryTest(PointerFixture):
    def test_mutation_delivery_evidence_is_observation_not_input(self) -> None:
        self.assertEqual(gate.catalog_operation_stream("script-await-mutation-delivery", {
            "delivery": "mutation-observer",
            "state": {"before": ["initial"], "after": ["mutation"]},
        }), [])

    @staticmethod
    def settled_mutation_evidence() -> tuple[JsonObject, JsonObject]:
        expected: JsonObject = {"log": ["mutation", "resize"]}
        evidence: JsonObject = {
            "schema": "krr-html84-operation-evidence-v1",
            "kind": "script-await-mutation-delivery",
            "status": "observed",
            "sourceSha256Before": "a" * 64,
            "sourceSha256After": "a" * 64,
            "preFrame": {"generation": 1, "scrollY": 0},
            "postFrame": {"generation": 1, "scrollY": 0},
            "target": {"visible": True, "nodeId": 1, "selector": "#observed"},
            "state": {"before": expected, "after": expected},
            "steps": [{"kind": "session-load-settled-observer-state",
                       "stateBefore": expected, "stateAfter": expected}],
            "delivery": "session-load-settled",
        }
        return evidence, expected

    def test_settled_mutation_evidence_matches_fixture_state_and_raw_report(self) -> None:
        evidence, expected = self.settled_mutation_evidence()
        self.assertEqual(gate.catalog_operation_stream(
            "script-await-mutation-delivery", evidence, expected, expected), [])

    def test_settled_mutation_rejects_malformed_or_unbound_evidence(self) -> None:
        evidence, expected = self.settled_mutation_evidence()
        json_array(evidence["steps"])[0] = {
            "kind": "generic-observation", "stateBefore": expected, "stateAfter": expected,
        }
        with self.assertRaisesRegex(ValueError, "fixture callback log"):
            gate.catalog_operation_stream("script-await-mutation-delivery", evidence,
                                          expected, expected)

        evidence, expected = self.settled_mutation_evidence()
        json_array(evidence["steps"]).append({
            "kind": "session-load-settled-observer-state",
            "stateBefore": expected, "stateAfter": expected,
        })
        with self.assertRaisesRegex(ValueError, "fixture callback log"):
            gate.catalog_operation_stream("script-await-mutation-delivery", evidence,
                                          expected, expected)

        evidence, expected = self.settled_mutation_evidence()
        json_object(evidence["state"])["after"] = {"log": ["wrong"]}
        with self.assertRaisesRegex(ValueError, "fixture callback log"):
            gate.catalog_operation_stream("script-await-mutation-delivery", evidence,
                                          expected, expected)

    def test_settled_mutation_rejects_raw_state_and_other_operation_kind(self) -> None:
        evidence, expected = self.settled_mutation_evidence()
        with self.assertRaisesRegex(ValueError, "fixture callback log"):
            gate.catalog_operation_stream("script-await-mutation-delivery", evidence,
                                          expected, {"log": ["wrong"]})
        with self.assertRaisesRegex(ValueError, "observation/reopen"):
            gate.catalog_operation_stream("script-load-observe", evidence, expected, expected)

    def test_fixture_expected_observer_log_comes_from_pinned_fixture_json(self) -> None:
        fixture = Path(__file__).parents[2] / "tests/fixtures/html/aspects/script-observers.html"
        self.assertEqual(gate._fixture_expected_state(fixture), [
            "takeRecords", "mutation", "resize", "intersection",
        ])

    def test_filled_save_replays_only_observed_pointer_and_text_steps(self) -> None:
        input_steps = self.pointer_steps()
        save_steps = [dict(step, targetNodeId=8, x=30.0, y=40.0) for step in self.pointer_steps()]
        steps = [*input_steps, {"kind": "text", "targetNodeId": 7,
                                "text": "架空の名称", "before": "", "after": "架空の名称"},
                 *save_steps]
        stream = gate.catalog_operation_stream("input-state-filled-save", {"steps": steps})
        self.assertEqual([item["kind"] for item in stream], [
            "pointer_move", "pointer_down", "pointer_up", "text",
            "pointer_move", "pointer_down", "pointer_up",
        ])
