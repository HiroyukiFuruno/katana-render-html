from __future__ import annotations

import re

import verify_html_performance_evidence as gate
from html_production_condition_inputs import _preflight_condition_transport_refs
from html_production_encoding import write
from html_production_preparation_contract import ConditionPlan, PreparedRun
from html_production_resume_context import _resume_condition_plan
from html_production_selection import _row_condition_id, _select_batch_rows


def plan_conditions(
    setup: PreparedRun,
) -> ConditionPlan:
    catalog_conditions = setup.selection.catalog_conditions
    condition_ids = setup.request.condition_ids
    dom = setup.workspace.dom
    fixture = setup.workspace.fixture
    max_conditions = setup.request.max_conditions
    output = setup.request.output
    partial_condition_id = setup.selection.partial_condition_id
    plan = setup.workspace.plan
    plan_path = setup.workspace.plan_path
    plan_pin = setup.workspace.plan_pin
    resumed_bundle = setup.selection.resumed_bundle
    resumed_id_set = setup.selection.resumed_id_set
    resumed_receipt = setup.selection.resumed_receipt
    selected_ids = setup.selection.selected_ids
    measurement_rows: list[gate.JsonObject] = []
    if catalog_conditions is None:
        assert fixture is not None and plan_path is not None and dom is not None and plan is not None and plan_pin is not None
        for width, height in gate.VIEWPORTS:
            measurement_rows.append({"fixture": fixture, "fixture_sha256": gate.sha256(fixture),
                "plan_path": plan_path, "plan": plan, "plan_pin": plan_pin,
                "dom": dom, "dom_sha256": gate.sha256(dom),
                "viewport": {"width": width, "height": height, "scale": 1},
                "folder_name": f"{width}x{height}", "catalog": False})
    else:
        for condition in catalog_conditions:
            label = re.sub(r"[^a-zA-Z0-9.-]+", "_", condition["condition_id"])
            condition_dir = output / "conditions" / label
            condition_dir.mkdir(parents=True)
            condition_plan_path = condition_dir / "operation-plan.json"
            condition_plan_pin = write(condition_plan_path, condition["operation_plan"])
            measurement_rows.append({"fixture": condition["fixture"],
                "fixture_sha256": condition["fixture_sha256"],
                "plan_path": condition_plan_path, "plan": condition["operation_plan"],
                "plan_pin": condition_plan_pin, "dom": None, "dom_sha256": "",
                "viewport": condition["viewport"], "folder_name": label, "catalog": True,
                "condition_id": condition["condition_id"], "case_id": condition["case_id"],
                "state": condition["state"], "operation_kind": condition["operation_kind"],
                "target_selector": condition["target_selector"],
                "operation_evidence": condition["operation_evidence"],
                "capture": condition["capture"], "link_captures": condition["link_captures"],
                "chrome_capture": condition["chrome_capture"],
                "chrome_receipt": condition["chrome_receipt"],
                "font_identity_request": condition["font_identity_request"],
                "font_identity_response": condition["font_identity_response"],
                "font_identity_binary_path": condition["font_identity_binary_path"],
                "font_identity_binary_sha256": condition["font_identity_binary_sha256"]})
    if resumed_receipt is not None and resumed_bundle is not None:
        for row in measurement_rows:
            condition_id = _row_condition_id(row)
            old_path, old_plan, old_pin = _resume_condition_plan(
                resumed_bundle, resumed_receipt, condition_id,
                gate._object(row["plan"], "current condition plan"),
            )
            row["plan_path"], row["plan"], row["plan_pin"] = old_path, old_plan, old_pin
    all_measurement_rows = measurement_rows
    condition_transport_refs = _preflight_condition_transport_refs(all_measurement_rows, resumed_bundle)
    all_condition_ids = ([_row_condition_id(row) for row in all_measurement_rows]
                         if catalog_conditions is not None else [])
    gate.require(len(all_condition_ids) == len(set(all_condition_ids)),
                 "measurement condition ids are duplicated")
    if catalog_conditions is not None:
        measurement_rows = _select_batch_rows(
            all_measurement_rows, resumed_id_set, max_conditions, condition_ids,
            partial_condition_id=partial_condition_id,
        )
        gate.require([_row_condition_id(row) for row in measurement_rows] == selected_ids,
                     "batch selection changed")
    return ConditionPlan(
        measurement_rows=measurement_rows, all_measurement_rows=all_measurement_rows,
        condition_transport_refs=condition_transport_refs, all_condition_ids=all_condition_ids,
    )
