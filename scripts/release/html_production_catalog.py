from __future__ import annotations

from pathlib import Path

import verify_html_performance_evidence as gate
from html_production_catalog_action import verify_operation
from html_production_catalog_types import CatalogCondition, Viewport
from html_production_pins import (
    FilePin,
    SizedFilePin,
    _catalog_probe_file,
    _pinned_file,
)


def load_catalog_conditions(
    root: Path, manifest_path: Path,
) -> tuple[list[CatalogCondition], FilePin, FilePin, gate.CatalogBinaryRefs]:
    _pinned_file(manifest_path, gate.sha256(manifest_path))
    manifest = gate.read_json(manifest_path)
    gate.require(manifest.get("profile") == "catalog-stage90-captures"
                 and manifest.get("acceptance") is False,
                 "catalog performance input must be the non-accepted stage90 capture manifest")

    def read_catalog_file(pin: gate.FilePin) -> Path:
        path = Path(gate._text(pin.get("path"), "catalog binary proof file path"))
        checksum = gate._text(pin.get("sha256"), "catalog binary proof file SHA")
        _pinned_file(path, checksum)
        return path

    binary_refs = gate.validate_catalog_binary_proof(manifest, read_catalog_file)
    plan_path = Path(gate._text(manifest.get("planPath"), "catalog plan path"))
    plan_sha = gate._text(manifest.get("planSha256"), "catalog plan SHA")
    _pinned_file(plan_path, plan_sha)
    plan = gate.read_json(plan_path)
    gate.require(plan.get("profile") == "krr-html84-condition-plan-v1"
                 and plan.get("acceptance") is False,
                 "catalog stage90 condition plan profile differs")
    catalog_path = Path(gate._text(manifest.get("catalogPath"), "feature catalog path"))
    catalog_sha = gate._text(manifest.get("catalogSha256"), "feature catalog SHA")
    _pinned_file(catalog_path, catalog_sha)
    gate.require(plan.get("catalogPath") == str(catalog_path)
                 and plan.get("catalogSha256") == catalog_sha,
                 "catalog plan is bound to a different feature catalog")
    expected_conditions = gate._objects(plan.get("conditions"), "catalog plan condition")
    captured_conditions = gate._objects(manifest.get("conditions"), "catalog capture condition")
    gate.require(len(expected_conditions) == 84 and len(captured_conditions) == 84,
                 "catalog plan and capture manifest must contain exactly 84 conditions")
    by_id = {gate._text(item.get("conditionId"), "capture condition id"): item
             for item in captured_conditions}
    gate.require(len(by_id) == len(captured_conditions), "catalog capture condition ids are duplicated")
    binary_sha = gate._text(manifest.get("binarySha256"), "catalog capture binary SHA")
    gate.digest(binary_sha)
    font_probe = gate._object(manifest.get("fontIdentityProbe"), "font identity probe pins")
    font_request = _catalog_probe_file(font_probe.get("request"), "font identity request")
    font_response = _catalog_probe_file(font_probe.get("response"), "font identity response")
    font_binary = gate._object(font_probe.get("binary"), "font identity probe binary pin")
    font_binary_path = Path(gate._text(font_binary.get("path"), "font probe binary path"))
    font_binary_sha = gate._text(font_binary.get("sha256"), "font probe binary SHA")
    _pinned_file(font_binary_path, font_binary_sha)
    conditions: list[CatalogCondition] = []
    evidence_paths: set[Path] = set()
    evidence_shas: set[str] = set()
    for expected in expected_conditions:
        condition_id = gate._text(expected.get("conditionId"), "condition id")
        captured = by_id.get(condition_id)
        if captured is None:
            raise ValueError(f"catalog capture is missing {condition_id}")
        fixture = Path(gate._text(expected.get("fixturePath"), "condition fixture path"))
        source_sha = gate._text(expected.get("sourceSha256"), "condition source SHA")
        _pinned_file(fixture, source_sha)
        viewport = gate._object(expected.get("viewport"), "catalog viewport")
        viewport_value: Viewport = {
            "width": gate._integer(viewport.get("width"), "viewport width"),
            "height": gate._integer(viewport.get("height"), "viewport height"),
            "scale": gate._integer(viewport.get("scale"), "viewport scale"),
        }
        expected_id = (f"{expected.get('caseId')}/{expected.get('state')}/"
                       f"{viewport_value['width']}x{viewport_value['height']}@{viewport_value['scale']}")
        gate.require(condition_id == expected_id, f"catalog condition id does not bind its tuple: {condition_id}")
        for field in ("caseId", "state", "operationKind", "targetSelector", "sourceSha256"):
            gate.require(captured.get(field) == expected.get(field),
                         f"catalog capture {field} differs for {condition_id}")
        gate.require(captured.get("binarySha256") == binary_sha,
                     f"catalog capture binary differs: {condition_id}")
        gate.require(captured.get("viewport") == viewport_value,
                     f"catalog capture viewport differs for {condition_id}")
        raw_path = Path(gate._text(captured.get("krrReportPath"), "raw KRR report path"))
        raw_sha = gate._text(captured.get("krrReportSha256"), "raw KRR report SHA")
        _pinned_file(raw_path, raw_sha)
        gate.require(raw_path not in evidence_paths and raw_sha not in evidence_shas,
                     "catalog conditions reuse a raw KRR evidence file")
        evidence_paths.add(raw_path)
        evidence_shas.add(raw_sha)
        raw_report = gate.read_json(raw_path)
        capture_path = Path(gate._text(raw_report.get("capturePath"), "raw KRR capture path"))
        capture_sha = gate._text(raw_report.get("captureSha256"), "raw KRR capture SHA")
        _pinned_file(capture_path, capture_sha)
        gate.require(captured.get("krrCapturePath") == str(capture_path)
                     and captured.get("krrCaptureSha256") == capture_sha
                     and captured.get("krrState") == raw_report.get("state"),
                     f"catalog manifest capture binding differs: {condition_id}")
        gate.require(gate._same_json(captured.get("chromeState"), raw_report.get("state")),
                     f"independent Chrome/KRR semantic state differs: {condition_id}")
        gate.require(captured.get("status") == "captured",
                     f"catalog raw capture is not finalized: {condition_id}")
        chrome_path = Path(gate._text(captured.get("chromeCapturePath"), "Chrome capture path"))
        chrome_sha = gate._text(captured.get("chromeCaptureSha256"), "Chrome capture SHA")
        chrome_receipt_path = Path(gate._text(captured.get("chromeReceiptPath"), "Chrome receipt path"))
        chrome_receipt_sha = gate._text(captured.get("chromeReceiptSha256"), "Chrome receipt SHA")
        _pinned_file(chrome_path, chrome_sha)
        _pinned_file(chrome_receipt_path, chrome_receipt_sha)
        chrome_capture_pin: SizedFilePin = {
            "path": str(chrome_path), "sha256": chrome_sha, "size": chrome_path.stat().st_size,
        }
        chrome_receipt_pin: SizedFilePin = {
            "path": str(chrome_receipt_path), "sha256": chrome_receipt_sha,
            "size": chrome_receipt_path.stat().st_size,
        }
        operation_plan, operation_kind, selector, link_captures = verify_operation(
            raw_report, captured, expected, condition_id, fixture, source_sha,
            binary_sha, raw_path, raw_sha, viewport_value,
        )
        conditions.append({
            "condition_id": condition_id,
            "case_id": operation_plan["caseId"],
            "state": operation_plan["state"],
            "operation_kind": operation_kind,
            "target_selector": selector,
            "fixture": fixture,
            "fixture_sha256": source_sha,
            "viewport": viewport_value,
            "operation_plan": operation_plan,
            "operation_evidence": {"path": str(raw_path), "sha256": raw_sha},
            "capture": {"path": str(capture_path), "sha256": capture_sha},
            "chrome_capture": chrome_capture_pin,
            "chrome_receipt": chrome_receipt_pin,
            "font_identity_request": font_request,
            "font_identity_response": font_response,
            "font_identity_binary_path": str(font_binary_path),
            "font_identity_binary_sha256": font_binary_sha,
            "link_captures": link_captures,
        })
    return (conditions,
            {"path": str(manifest_path), "sha256": gate.sha256(manifest_path)},
            {"path": str(plan_path), "sha256": plan_sha},
            binary_refs)
