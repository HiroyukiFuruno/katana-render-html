from __future__ import annotations

from html_verify_fields import JsonObject
from html_verify_fixture import _same_json
from html_verify_guard import require
from html_verify_json_fields import _object, _objects
from html_verify_navigation import navigation_inputs
from html_verify_numbers import _integer
from html_verify_pointer import _catalog_pointer_stream
from html_verify_script_events import script_inputs
from html_verify_script_resources import resource_inputs
from html_verify_script_timers import timer_inputs


def catalog_operation_stream(operation_kind: str, evidence_value: object,
                             expected_state: object | None = None,
                             report_state: object | None = None) -> list[JsonObject]:
    evidence = _object(evidence_value, "typed operation evidence")
    steps = _objects(evidence.get("steps", []), "catalog operation step")
    if operation_kind in {"load-and-observe-target", "script-load-observe",
                          "input-state-empty", "input-state-disabled-observe"}:
        require(not steps, "catalog observation/reopen operation unexpectedly dispatched inputs")
        expected_delivery = {
            "load-and-observe-target": "session-load",
            "script-load-observe": "session-load",
        }.get(operation_kind)
        if expected_delivery is not None:
            require(evidence.get("delivery") == expected_delivery,
                    "catalog observation operation delivery evidence differs")
        return []
    if operation_kind == "script-await-mutation-delivery":
        state = _object(evidence.get("state"), "mutation operation state")
        require("before" in state and "after" in state,
                "mutation operation state transition is missing")
        if evidence.get("delivery") == "mutation-observer":
            require(not _same_json(state["before"], state["after"]),
                    "mutation observer did not prove a state transition")
            return []
        require(evidence.get("delivery") == "session-load-settled"
                and set(state) == {"before", "after"}
                and set(evidence) == {
                    "schema", "kind", "status", "sourceSha256Before", "sourceSha256After",
                    "preFrame", "postFrame", "target", "state", "steps", "delivery",
                }
                and evidence.get("status") == "observed"
                and len(steps) == 1
                and set(steps[0]) == {"kind", "stateBefore", "stateAfter"}
                and steps[0].get("kind") == "session-load-settled-observer-state"
                and expected_state is not None and report_state is not None
                and all(_same_json(value, expected_state) for value in (
                    state["before"], state["after"], steps[0]["stateBefore"],
                    steps[0]["stateAfter"], report_state,
                )),
                "settled mutation evidence differs from its fixture callback log")
        return []
    if operation_kind in {"input-state-selected", "input-state-expanded", "navigation-pointer-click"}:
        stream = _catalog_pointer_stream(steps)
        if operation_kind == "navigation-pointer-click":
            require(isinstance(evidence.get("hashBefore"), str)
                    and isinstance(evidence.get("hashAfter"), str)
                    and evidence.get("hashAfter") != evidence.get("hashBefore")
                    and evidence.get("destination") == evidence.get("hashAfter"),
                    "navigation operation lacks its actual requested hash transition")
        return stream
    if operation_kind == "input-state-filled-save":
        require(len(steps) == 7 and [step.get("kind") for step in steps] ==
                ["move", "down", "up", "text", "move", "down", "up"],
                "filled/save operation evidence is missing its exact pointer/text sequence")
        stream = _catalog_pointer_stream(steps[:3])
        text_step = steps[3]
        require(set(text_step) == {"kind", "targetNodeId", "text", "before", "after"}
                and text_step.get("text") == "架空の名称"
                and _integer(text_step.get("targetNodeId"), "text target node") > 0
                and text_step.get("targetNodeId") == steps[0].get("targetNodeId")
                and text_step.get("after") == text_step.get("text")
                and isinstance(text_step.get("before"), str),
                "filled/save text evidence differs")
        stream.append({"kind": "text", "text": text_step["text"]})
        stream.extend(_catalog_pointer_stream(steps[4:]))
        return stream
    if operation_kind == "input-state-focus-visible-tab":
        require(len(steps) == 1 and steps[0].get("kind") == "key" and steps[0].get("key") == "Tab"
                and _integer(steps[0].get("targetNodeId"), "Tab target node") > 0,
                "focus-visible operation is missing its actual Tab key step")
        return [{"kind": "key_down", "key": "Tab"}]
    if operation_kind == "navigation-all-pointer-clicks":
        return navigation_inputs(evidence, steps)
    if operation_kind == "script-await-timer-microtask":
        return timer_inputs(evidence, steps, expected_state, report_state)
    if operation_kind == "script-real-events":
        return script_inputs(evidence, steps, expected_state, report_state)
    if operation_kind == "script-await-resource-font":
        return resource_inputs(evidence, steps, expected_state, report_state)
    raise ValueError(f"unsupported finite catalog operation: {operation_kind}")
