from __future__ import annotations

from collections.abc import Sequence
from pathlib import Path

import verify_html_performance_evidence as gate
from html_production_pins import FilePin, _pinned_file


def _condition_pin_file(value: object, resumed_bundle: gate.Bundle | None) -> Path:
    raw = gate._object(value, "condition reference")
    path = gate._text(raw.get("path"), "condition reference path")
    checksum = gate._text(raw.get("sha256"), "condition reference SHA")
    gate.digest(checksum)
    pin: FilePin = {"path": path, "sha256": checksum}
    if resumed_bundle is not None:
        gate.require(path in resumed_bundle.files, "condition reference absent from resumed bundle")
        return resumed_bundle.file(pin)
    physical = Path(path)
    _pinned_file(physical, checksum)
    return physical


def _condition_provenance(row: gate.JsonObject, resumed_bundle: gate.Bundle | None) -> list[gate.JsonObject]:
    evidence = _condition_pin_file(row["operation_evidence"], resumed_bundle)
    return gate.provenance_file_refs(
        gate.read_json(evidence), file_resolver=lambda pin: _condition_pin_file(pin, resumed_bundle))


def _preflight_condition_transport_refs(
    rows: Sequence[gate.JsonObject], resumed_bundle: gate.Bundle | None,
) -> list[FilePin]:
    """Validate the condition-owned transport closure before host inventory."""
    pins: dict[str, FilePin] = {}
    def add(value: object, label: str) -> None:
        raw = gate._object(value, label)
        pin: FilePin = {"path": gate._text(raw.get("path"), label + " path"),
                        "sha256": gate._text(raw.get("sha256"), label + " SHA")}
        gate.digest(pin["sha256"])
        previous = pins.get(pin["path"])
        gate.require(previous is None or previous == pin, "condition transport pin conflicts")
        if previous is not None:
            return
        _condition_pin_file(pin, resumed_bundle)
        pins[pin["path"]] = pin
    for row in rows:
        add({"path": str(row["fixture"]), "sha256": row["fixture_sha256"]}, "fixture")
        add(row["plan_pin"], "operation plan")
        if not row["catalog"]:
            add({"path": str(row["dom"]), "sha256": row["dom_sha256"]}, "DOM evidence")
            continue
        for role in ("operation_evidence", "capture", "chrome_capture", "chrome_receipt",
                     "font_identity_request", "font_identity_response"):
            add(row[role], role)
        add({"path": row["font_identity_binary_path"],
             "sha256": row["font_identity_binary_sha256"]}, "font probe")
        for pin in gate._objects(row["link_captures"], "link captures"):
            add(pin, "link capture")
        for pin in _condition_provenance(row, resumed_bundle):
            add(pin, "provenance")
    return list(pins.values())
