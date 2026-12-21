from __future__ import annotations

import math
from pathlib import Path

import verify_html_performance_evidence as gate
from html_production_catalog_capture import _catalog_operation_stream
from html_production_catalog_types import CatalogOperationPlan, Viewport
from html_production_pins import FilePin, _pinned_file


def verify_operation(
    raw_report: gate.JsonObject, captured: gate.JsonObject, expected: gate.JsonObject,
    condition_id: str, fixture: Path, source_sha: str, binary_sha: str, raw_path: Path,
    raw_sha: str, viewport_value: Viewport,
) -> tuple[CatalogOperationPlan, str, str | None, list[FilePin]]:
    operation_kind = gate._text(expected.get("operationKind"), "operation kind")
    gate.require(raw_report.get("status") == "observed",
                 f"catalog raw report is not observed: {condition_id}")
    gate.require("unknownReason" not in raw_report,
                 f"observed catalog report carries an unknown reason: {condition_id}")
    raw_viewport = gate._object(raw_report.get("viewport"), "raw report viewport")
    gate.require(raw_report.get("conditionId") == condition_id
                 and raw_report.get("caseId") == expected.get("caseId")
                 and raw_report.get("boundaryState") == expected.get("state")
                 and raw_report.get("operationKind") == operation_kind
                 and raw_report.get("htmlSha256") == source_sha
                 and raw_report.get("binarySha256") == binary_sha
                 and raw_viewport == viewport_value,
                 f"catalog raw report identity differs: {condition_id}")
    evidence = gate._object(raw_report.get("operationEvidence"), "typed operation evidence")
    gate.require(captured.get("operationEvidence") == evidence,
                 f"catalog manifest operation evidence differs: {condition_id}")
    gate.require(evidence.get("schema") == "krr-html84-operation-evidence-v1"
                 and evidence.get("kind") == operation_kind
                 and evidence.get("sourceSha256Before") == source_sha
                 and evidence.get("sourceSha256After") == source_sha,
                 f"catalog operation evidence identity differs: {condition_id}")
    for frame_name in ("preFrame", "postFrame"):
        frame = gate._object(evidence.get(frame_name), "catalog operation frame")
        gate.require(gate._integer(frame.get("generation"), "catalog frame generation") > 0,
                     f"catalog frame generation is missing: {condition_id}")
        scroll = gate._numeric(frame.get("scrollY"), "catalog frame scroll")
        gate.require(math.isfinite(scroll) and scroll >= 0,
                     f"catalog frame scroll is invalid: {condition_id}")
    state = gate._object(evidence.get("state"), "catalog semantic state evidence")
    gate.require("before" in state and "after" in state,
                 f"catalog state transition evidence is missing: {condition_id}")
    frame = gate._object(raw_report.get("frame"), "catalog captured frame")
    gate.require(gate._integer(frame.get("generation"), "captured frame generation") > 0,
                 f"catalog captured frame generation is missing: {condition_id}")
    content_height = gate._numeric(frame.get("contentHeight"), "captured content height")
    scroll_y = gate._numeric(frame.get("scrollY"), "captured scroll")
    gate.require(math.isfinite(content_height) and content_height > 0
                 and math.isfinite(scroll_y) and scroll_y >= 0
                 and raw_report.get("targetVisible") is True,
                 f"catalog frame or target visibility is unverified: {condition_id}")
    target = gate._object(evidence.get("target"), "catalog operation target")
    selector_value = expected.get("targetSelector")
    selector = None if selector_value is None else gate._text(selector_value, "target selector")
    gate.require(target.get("visible") is True and gate._integer(target.get("nodeId"), "target node id") > 0
                 and (selector is None or target.get("selector") == selector),
                 f"catalog target evidence differs: {condition_id}")
    link_captures: list[FilePin] = []
    if operation_kind == "navigation-all-pointer-clicks":
        for link in gate._objects(evidence.get("links"), "catalog TOC link"):
            link_capture_path = Path(gate._text(link.get("capturePath"), "TOC link capture path"))
            link_capture_sha = gate._text(link.get("captureSha256"), "TOC link capture SHA")
            _pinned_file(link_capture_path, link_capture_sha)
            link_captures.append({"path": str(link_capture_path), "sha256": link_capture_sha})
    expected_operation_state = (
        gate._fixture_expected_state(fixture)
        if operation_kind in {
            "script-await-timer-microtask",
            "script-await-mutation-delivery",
            "script-real-events",
            "script-await-resource-font",
        }
        else None
    )
    stream = _catalog_operation_stream(
        operation_kind, evidence, expected_operation_state, raw_report.get("state")
    )
    operation_plan: CatalogOperationPlan = {
        "profile": "catalog-plan84", "conditionId": condition_id,
        "caseId": gate._text(expected.get("caseId"), "case id"),
        "state": gate._text(expected.get("state"), "boundary state"),
        "operationKind": operation_kind, "targetSelector": selector,
        "fixtureSha256": source_sha, "viewport": viewport_value,
        "operationEvidencePath": str(raw_path), "operationEvidenceSha256": raw_sha,
        "evidenceBinarySha256": binary_sha, "operationStream": stream,
    }
    return operation_plan, operation_kind, selector, link_captures
