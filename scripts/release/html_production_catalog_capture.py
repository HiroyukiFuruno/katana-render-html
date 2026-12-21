from __future__ import annotations

import json
from collections.abc import Sequence
from pathlib import Path

import verify_html_performance_evidence as gate
from html_production_catalog_types import CatalogCondition
from html_production_pins import FilePin, _pinned_file


def validate_interaction(value: object, fixture_sha256: str) -> None:
    state = gate._object(value, "interaction evidence")
    interaction_states = gate._object(state["states"], "interaction states")
    js_state = gate._object(interaction_states["js"], "interaction JavaScript state")
    gate.require(state["inputSha256"] == fixture_sha256 and js_state == {"expanded": True, "result": "opened"}
                 and js_state["expanded"] is True, "real same-source interaction evidence absent")


def _catalog_operation_stream(
    operation_kind: str,
    evidence: gate.JsonObject,
    expected_state: object | None = None,
    report_state: object | None = None,
) -> list[gate.JsonObject]:
    return gate.catalog_operation_stream(operation_kind, evidence, expected_state, report_state)


def _validate_catalog_capture_envelope(stdout: bytes, manifest_pin: FilePin,
                                       plan_pin: FilePin,
                                       conditions: Sequence[CatalogCondition]) -> gate.JsonObject:
    envelope = gate._object(json.loads(stdout, object_pairs_hook=gate.unique_object),
                            "strict Chrome capture validation output")
    gate.require(envelope.get("schema") == "krr-html84-independent-stage90-validation-v1"
                 and envelope.get("threshold") == 90
                 and envelope.get("measurement") == "not-performed"
                 and envelope.get("manifestPath") == manifest_pin["path"]
                 and envelope.get("manifestSha256") == manifest_pin["sha256"]
                 and envelope.get("planPath") == plan_pin["path"]
                 and envelope.get("planSha256") == plan_pin["sha256"],
                 "strict Chrome capture validation manifest/plan binding differs")
    rows = gate._objects(envelope.get("conditions"), "validated Chrome conditions")
    gate.require(len(rows) == len(conditions) == 84,
                 "strict Chrome capture validation must cover exactly 84 conditions")
    by_id = {gate._text(row.get("conditionId"), "validated condition id"): row for row in rows}
    gate.require(len(by_id) == len(rows), "strict Chrome validation condition ids are duplicated")
    probe = gate._object(envelope.get("fontIdentityProbe"), "validated font identity probe pins")
    gate._text(probe.get("inventoryMethod"), "font inventory method")
    gate._text(probe.get("inventoryLimit"), "font inventory limit")
    first = conditions[0]
    gate.require(probe.get("request") == first["font_identity_request"]
                 and probe.get("response") == first["font_identity_response"]
                 and probe.get("binary") == {"path": first["font_identity_binary_path"],
                                              "sha256": first["font_identity_binary_sha256"]},
                 "validated font identity probe pins differ from catalog manifest")
    for condition in conditions:
        row = by_id.get(condition["condition_id"])
        if row is None:
            raise ValueError(f"strict Chrome validation is missing {condition['condition_id']}")
        gate.require(gate._numeric(row.get("score"), "independent image score") >= 90,
                     f"independent raw stage90 score is below 90: {condition['condition_id']}")
        gate._numeric(row.get("rmseScore"), "independent RMSE score")
        gate._numeric(row.get("maeScore"), "independent MAE score")
        for output_key, pin in (("capture", condition["chrome_capture"]),
                                ("receipt", condition["chrome_receipt"])):
            gate.require(row.get(output_key + "Path") == pin["path"]
                         and row.get(output_key + "Sha256") == pin["sha256"]
                         and gate._integer(row.get(output_key + "Size"), output_key + " size") == pin["size"],
                         f"strict Chrome {output_key} transport pin differs: {condition['condition_id']}")
            path = Path(pin["path"])
            _pinned_file(path, pin["sha256"])
            gate.require(path.stat().st_size == pin["size"],
                         f"strict Chrome {output_key} size changed: {condition['condition_id']}")
    return envelope
