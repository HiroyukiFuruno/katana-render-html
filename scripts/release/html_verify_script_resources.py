from __future__ import annotations

from html_verify_fields import JsonObject
from html_verify_fixture import _same_json
from html_verify_guard import require
from html_verify_json_fields import _object, _objects


def resource_inputs(
    evidence: JsonObject, steps: list[JsonObject], expected_state: object, report_state: object,
) -> list[JsonObject]:
    state = _object(evidence.get("state"), "resource/font operation state")
    settled_steps = _objects(evidence.get("steps", []), "resource/font operation step")
    require(
        evidence.get("delivery") == "session-load-settled"
        and set(evidence) == {
            "schema", "kind", "status", "sourceSha256Before", "sourceSha256After",
            "preFrame", "postFrame", "target", "state", "steps", "delivery",
        }
        and evidence.get("status") == "observed"
        and set(state) == {"before", "after"}
        and len(settled_steps) == 1
        and set(settled_steps[0]) == {"kind", "stateBefore", "stateAfter"}
        and settled_steps[0].get("kind") == "session-load-settled-resource-state"
        and _same_json(state["before"], state["after"])
        and _same_json(state["before"], settled_steps[0]["stateBefore"])
        and _same_json(state["after"], settled_steps[0]["stateAfter"])
        and expected_state is not None and report_state is not None
        and _same_json(state["before"], expected_state)
        and _same_json(report_state, expected_state),
        "resource/font operation lacks a verified settled resource state",
    )
    return []
