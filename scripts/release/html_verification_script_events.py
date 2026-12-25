from __future__ import annotations

from html_verification_context import JsonObject, gate
from html_verification_objects import json_array, json_object
from html_verification_pointer_fixture import PointerFixture


class ScriptEventsTest(PointerFixture):
    def test_missing_observed_key_up_fails_closed(self) -> None:
        evidence = self.script_event_evidence()
        json_array(evidence["events"]).pop(3)
        with self.assertRaisesRegex(ValueError, "omits or reorders"):
            gate.catalog_operation_stream("script-real-events", evidence)

    @staticmethod
    def script_event_evidence() -> JsonObject:
        start = {"result": "", "key": ""}
        typed = {"result": "", "key": ""}
        keyed = {"result": "", "key": "Shift"}
        submitted = {"result": "capture>bubble>input>capture>bubble>submit", "key": "Shift"}
        events: list[JsonObject] = [
            {"type": "focus", "targetNodeId": 7, "focused": True,
             "stateBefore": start, "stateAfter": start},
            {"type": "input", "targetNodeId": 7,
             "stateBefore": start, "stateAfter": typed},
            {"type": "keydown", "targetNodeId": 7, "key": "Shift",
             "stateBefore": typed, "stateAfter": keyed},
            {"type": "keyup", "targetNodeId": 7, "key": "Shift",
             "stateBefore": keyed, "stateAfter": keyed},
            {"type": "click", "targetNodeId": 8,
             "stateBefore": keyed, "stateAfter": submitted},
            {"type": "submit", "targetNodeId": 9,
             "stateBefore": keyed, "stateAfter": submitted},
        ]
        steps = [
            *PointerFixture.pointer_steps(),
            {"kind": "text", "targetNodeId": 7, "text": "入力",
             "stateBefore": start, "stateAfter": typed},
            {"kind": "key_down", "targetNodeId": 7, "key": "Shift",
             "stateBefore": typed, "stateAfter": keyed},
            {"kind": "key_up", "targetNodeId": 7, "key": "Shift",
             "stateBefore": keyed, "stateAfter": keyed},
            *[
                {"kind": kind, "targetNodeId": 8, "x": 30.0, "y": 40.0}
                for kind in ("move", "down", "up")
            ],
        ]
        return {
            "schema": "krr-html84-operation-evidence-v1",
            "kind": "script-real-events",
            "status": "observed",
            "sourceSha256Before": "a" * 64,
            "sourceSha256After": "a" * 64,
            "preFrame": {"generation": 1, "scrollY": 0},
            "postFrame": {"generation": 1, "scrollY": 0},
            "target": {"visible": True, "nodeId": 7, "selector": "#field"},
            "steps": steps,
            "events": events,
            "state": {"before": start, "after": submitted},
            "delivery": "session-load",
        }

    def test_script_real_events_replays_exact_ordered_dispatch_trace(self) -> None:
        evidence = self.script_event_evidence()
        expected = {"result": "capture>bubble>input>capture>bubble>submit", "key": "Shift"}
        stream = gate.catalog_operation_stream("script-real-events", evidence, expected, expected)
        self.assertEqual([item["kind"] for item in stream], [
            "pointer_move", "pointer_down", "pointer_up", "text", "key_down", "key_up",
            "pointer_move", "pointer_down", "pointer_up",
        ])
        self.assertEqual(stream[3]["text"], "入力")
        self.assertEqual(stream[4]["key"], "Shift")
        self.assertEqual(stream[5]["key"], "Shift")

    def test_script_real_events_rejects_missing_reordered_extra_and_mismatched_evidence(self) -> None:
        evidence = self.script_event_evidence()
        evidence["events"] = json_array(evidence["events"])[:3] + json_array(evidence["events"])[4:]
        with self.assertRaisesRegex(ValueError, "omits or reorders"):
            gate.catalog_operation_stream("script-real-events", evidence)

        evidence = self.script_event_evidence()
        json_array(evidence["steps"])[5], json_array(evidence["steps"])[4] = (
            json_array(evidence["steps"])[4], json_array(evidence["steps"])[5],
        )
        with self.assertRaisesRegex(ValueError, "dispatch order"):
            gate.catalog_operation_stream("script-real-events", evidence)

        evidence = self.script_event_evidence()
        json_array(evidence["steps"]).append({"kind": "key_up", "targetNodeId": 7, "key": "Shift"})
        with self.assertRaisesRegex(ValueError, "dispatch order"):
            gate.catalog_operation_stream("script-real-events", evidence)

        evidence = self.script_event_evidence()
        json_object(json_array(evidence["events"])[3])["targetNodeId"] = 8
        with self.assertRaisesRegex(ValueError, "bind to the observed dispatch"):
            gate.catalog_operation_stream("script-real-events", evidence)

        evidence = self.script_event_evidence()
        json_object(json_array(evidence["steps"])[5])["stateAfter"] = {"value": "wrong"}
        with self.assertRaisesRegex(ValueError, "state differs"):
            gate.catalog_operation_stream("script-real-events", evidence)

        evidence = self.script_event_evidence()
        json_array(evidence["events"])[2], json_array(evidence["events"])[3] = (
            json_array(evidence["events"])[3], json_array(evidence["events"])[2],
        )
        with self.assertRaisesRegex(ValueError, "omits or reorders"):
            gate.catalog_operation_stream("script-real-events", evidence)

        evidence = self.script_event_evidence()
        evidence["delivery"] = "unknown"
        with self.assertRaisesRegex(ValueError, "fresh fixture load"):
            gate.catalog_operation_stream("script-real-events", evidence)

        evidence = self.script_event_evidence()
        evidence["unexpected"] = True
        with self.assertRaisesRegex(ValueError, "fresh fixture load"):
            gate.catalog_operation_stream("script-real-events", evidence)

        evidence = self.script_event_evidence()
        with self.assertRaisesRegex(ValueError, "operation state differs"):
            gate.catalog_operation_stream("script-real-events", evidence,
                                          {"result": "different"},
                                          {"result": "different"})
