"""Regression tests for the click behavior identity contract."""

from __future__ import annotations

from copy import deepcopy
import unittest

from html_performance_click_identity import click_digest
import verify_html_performance_evidence as gate


FIXTURE_SHA = "a" * 64
BINARY_SHA = "b" * 64
VIEWPORT = {"width": 1280, "height": 900, "scale": 1}


def pointer(node: int, x: int, y: int) -> list[dict[str, object]]:
    return [{"kind": kind, "targetNodeId": node, "x": x, "y": y}
            for kind in ("move", "down", "up")]


def documents(kind: str, x: int = 314, y: int = 271) -> tuple[dict[str, object], dict[str, object]]:
    node = 17 if kind == "navigation-pointer-click" else 23
    trace = pointer(node, x, y)
    if kind == "input-state-filled-save":
        steps = trace + [{"kind": "text", "targetNodeId": node, "text": "架空の名称",
                          "before": "旧名称", "after": "架空の名称"}] + pointer(node, x, y)
        plan_state = "empty"
        observed_state = "filled"
        navigation: dict[str, object] | None = None
    else:
        steps = trace
        plan_state = "#before"
        observed_state = "#after"
        navigation = {"hashBefore": "#before", "hashAfter": "#after",
                      "destination": "#after", "destinationTarget": "main"}
    plan: dict[str, object] = {
        "profile": "catalog-plan84", "conditionId": kind + "/1280x900@1",
        "caseId": kind + "-case", "state": plan_state, "operationKind": kind,
        "targetSelector": "#target", "fixtureSha256": FIXTURE_SHA,
        "evidenceBinarySha256": BINARY_SHA, "viewport": deepcopy(VIEWPORT), "operationStream": [
            {"kind": "pointer_move", "x": x, "y": y},
            {"kind": "pointer_down", "x": x, "y": y, "button": 0},
            {"kind": "pointer_up", "x": x, "y": y, "button": 0},
        ],
    }
    if kind == "input-state-filled-save":
        stream = gate._objects(plan["operationStream"], "planned operation stream")
        plan["operationStream"] = [*stream, {"kind": "text", "text": "架空の名称"}, *deepcopy(stream)]
    evidence: dict[str, object] = {
        "schema": "krr-html84-operation-evidence-v1", "kind": kind, "status": "observed",
        "sourceSha256Before": FIXTURE_SHA, "sourceSha256After": FIXTURE_SHA,
        "target": {"nodeId": node, "selector": "#target"}, "steps": steps,
        "delivery": "pointer-events", "state": observed_state, "events": ["click", "settled"],
        "postFrame": {"contentHeight": 1800, "scrollY": 0},
    }
    if navigation is not None:
        evidence.update(navigation)
    report: dict[str, object] = {
        "conditionId": plan["conditionId"], "caseId": plan["caseId"], "boundaryState": plan_state,
        "state": observed_state, "viewport": deepcopy(VIEWPORT), "operationKind": kind,
        "fixtureSha256": FIXTURE_SHA, "htmlSha256": FIXTURE_SHA,
        "binarySha256": BINARY_SHA, "evidenceBinarySha256": BINARY_SHA,
        "status": "observed", "operationEvidence": evidence,
    }
    return plan, report


class ClickIdentityTest(unittest.TestCase):
    def test_same_real_operation_with_different_coordinates_has_same_digest(self) -> None:
        for kind in ("navigation-pointer-click", "input-state-filled-save"):
            with self.subTest(kind=kind):
                first_plan, first_report = documents(kind)
                second_plan, second_report = documents(kind, 902, 603)
                self.assertEqual(click_digest(first_plan, first_report),
                                 click_digest(second_plan, second_report))

    def test_changed_target_input_destination_state_result_or_metadata_is_rejected(self) -> None:
        plan, report = documents("navigation-pointer-click")
        changed_target = deepcopy(report)
        target_evidence = gate._object(changed_target["operationEvidence"], "click evidence")
        target_evidence["target"] = {"nodeId": 99, "selector": "#other"}
        self.assertNotEqual(click_digest(plan, report), click_digest(plan, changed_target))
        changed_destination = deepcopy(report)
        destination_evidence = gate._object(changed_destination["operationEvidence"], "click evidence")
        destination_evidence.update(
            {"hashBefore": "#else-before", "hashAfter": "#else", "destination": "#else"})
        self.assertNotEqual(click_digest(plan, report), click_digest(plan, changed_destination))
        input_plan, input_report = documents("input-state-filled-save")
        changed_input = deepcopy(input_report)
        input_evidence = gate._object(changed_input["operationEvidence"], "click evidence")
        input_steps = gate._objects(input_evidence["steps"], "click steps")
        input_steps[3].update(
            {"text": "別の名称", "after": "別の名称"})
        with self.assertRaisesRegex(ValueError, "text evidence differs"):
            click_digest(input_plan, changed_input)
        changed_state = deepcopy(report)
        changed_state["state"] = "#other"
        changed_state_evidence = gate._object(changed_state["operationEvidence"], "click evidence")
        changed_state_evidence["state"] = "#other"
        self.assertNotEqual(click_digest(plan, report), click_digest(plan, changed_state))
        changed_output = deepcopy(report)
        gate._object(changed_output["operationEvidence"], "click evidence")["events"] = ["click", "different-output"]
        self.assertNotEqual(click_digest(plan, report), click_digest(plan, changed_output))
        for name, field, value in (
            ("result", "status", "failed"),
            ("metadata", "viewport", {"width": 960, "height": 720, "scale": 1}),
        ):
            with self.subTest(name=name):
                changed = deepcopy(report)
                changed[field] = value
                with self.assertRaises(ValueError):
                    click_digest(plan, changed)

    def test_rejects_matching_plan_and_observation_outside_the_viewport(self) -> None:
        for x, y in ((-1, 300), (1280, 0), (0, 900)):
            with self.subTest(x=x, y=y), self.assertRaises(ValueError):
                click_digest(*documents("navigation-pointer-click", x, y))

    def test_plan_report_mismatch_and_inconsistent_three_point_trace_are_rejected(self) -> None:
        plan, report = documents("navigation-pointer-click")
        mismatched = deepcopy(report)
        mismatched["operationKind"] = "input-state-filled-save"
        with self.assertRaises(ValueError):
            click_digest(plan, mismatched)
        malformed = deepcopy(report)
        malformed_evidence = gate._object(malformed["operationEvidence"], "click evidence")
        malformed_steps = gate._objects(malformed_evidence["steps"], "click steps")
        malformed_steps[2]["x"] = 315
        with self.assertRaisesRegex(ValueError, "coordinates differ"):
            click_digest(plan, malformed)


if __name__ == "__main__":
    unittest.main()
