from __future__ import annotations

from collections.abc import Mapping, Sequence
from pathlib import Path

import verify_html_performance_evidence as gate
from html_production_condition_inputs import _condition_provenance
from html_production_pins import FilePin, _pinned_file
from html_production_provenance_types import ArmPin


def _validate_planned_inputs(
    context_value: gate.JsonObject,
    plans: Sequence[tuple[gate.JsonObject, gate.JsonObject, gate.JsonObject | None,
                          list[gate.JsonObject], list[gate.JsonObject], list[gate.JsonObject]]],
) -> None:
    for expected, snapshot, capture, links, provenance, execution in plans:
        gate.validate_context_input_refs(context_value, expected, snapshot, capture,
                                         links, provenance, execution)


def _planned_transport_refs(
    plans: Sequence[tuple[gate.JsonObject, gate.JsonObject, gate.JsonObject | None,
                          list[gate.JsonObject], list[gate.JsonObject], list[gate.JsonObject]]],
    condition_refs: Sequence[FilePin], bundles: Sequence[gate.Bundle],
    transport_sources: Mapping[str, Path],
) -> list[FilePin]:
    pins = {pin["path"]: pin for pin in condition_refs}
    for expected, snapshot, capture, links, provenance, execution in plans:
        required = gate._required_context_input_refs(expected, snapshot, capture, links, provenance, execution)
        for value in required:
            path = gate._text(value.get("path"), "planned transport path")
            checksum = gate._text(value.get("sha256"), "planned transport SHA")
            gate.digest(checksum)
            pin: FilePin = {"path": path, "sha256": checksum}
            previous = pins.get(path)
            gate.require(previous is None or previous == pin, "planned transport pin conflicts")
            if previous is not None:
                continue
            source_bundle = next((bundle for bundle in bundles if path in bundle.files), None)
            if source_bundle is not None:
                source_bundle.file(pin)
            else:
                _pinned_file(transport_sources.get(path, Path(path)), checksum)
            pins[path] = pin
    return list(pins.values())


def _preflight_planned_transport(
    root: Path, rows: Sequence[gate.JsonObject], snapshot: gate.JsonObject,
    arms: Mapping[str, ArmPin], binaries: Mapping[str, gate.JsonObject],
    reference_contract: gate.JsonObject | None, catalog_refs: Mapping[str, object],
    condition_refs: Sequence[FilePin], bundles: Sequence[gate.Bundle],
    transport_sources: Mapping[str, Path], resumed_bundle: gate.Bundle | None,
    owner_lock: tuple[bytes, str] | None = None,
) -> list[FilePin]:
    plans: list[tuple[gate.JsonObject, gate.JsonObject, gate.JsonObject | None,
                      list[gate.JsonObject], list[gate.JsonObject], list[gate.JsonObject]]] = []
    for row in rows:
        dom_ref = (row["operation_evidence"] if row["catalog"] else
                   {"path": str(row["dom"]), "sha256": row["dom_sha256"]})
        expected: gate.JsonObject = {"arms": dict(arms), "fixture_sha256": row["fixture_sha256"],
                                     "operationPlanRef": row["plan_pin"], "domStateRef": dom_ref}
        if reference_contract is not None:
            expected["referenceParent"] = reference_contract
        capture: gate.JsonObject | None = None
        links: list[gate.JsonObject] = []
        provenance: list[gate.JsonObject] = []
        if row["catalog"]:
            expected.update(catalog_refs)
            expected.update({"catalogCondition": {"fixture_path": str(row["fixture"])},
                "operationEvidenceRef": row["operation_evidence"], "chromeCaptureRef": row["chrome_capture"],
                "chromeReceiptRef": row["chrome_receipt"], "fontIdentityRequestRef": row["font_identity_request"],
                "fontIdentityResponseRef": row["font_identity_response"],
                "fontIdentityProbeBinary": {"path": row["font_identity_binary_path"],
                                            "sha256": row["font_identity_binary_sha256"]}})
            capture = gate._object(row["capture"], "capture")
            links = gate._objects(row["link_captures"], "link captures")
            provenance = _condition_provenance(row, resumed_bundle)
        execution = gate.planned_execution_inputs(
            root, expected, binaries,
            controller_lock_sha=owner_lock[1] if owner_lock is not None else None,
        )
        plans.append((expected, snapshot, capture, links, provenance, execution))
    return _planned_transport_refs(plans, condition_refs, bundles, transport_sources)
