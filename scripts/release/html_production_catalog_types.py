from __future__ import annotations

from pathlib import Path
from typing import TypedDict

import verify_html_performance_evidence as gate
from html_production_pins import FilePin, SizedFilePin


class Viewport(TypedDict):
    width: int
    height: int
    scale: int


class OperationPlan(TypedDict):
    fixture_sha256: str
    operation: str
    x: float
    y: float
    expected_dom_state_path: str
    expected_dom_state_sha256: str


class CatalogOperationPlan(TypedDict):
    profile: str
    conditionId: str
    caseId: str
    state: str
    operationKind: str
    targetSelector: str | None
    fixtureSha256: str
    viewport: Viewport
    operationEvidencePath: str
    operationEvidenceSha256: str
    evidenceBinarySha256: str
    operationStream: list[gate.JsonObject]


class CatalogCondition(TypedDict):
    condition_id: str
    case_id: str
    state: str
    operation_kind: str
    target_selector: str | None
    fixture: Path
    fixture_sha256: str
    viewport: Viewport
    operation_plan: CatalogOperationPlan
    operation_evidence: FilePin
    capture: FilePin
    chrome_capture: SizedFilePin
    chrome_receipt: SizedFilePin
    font_identity_request: SizedFilePin
    font_identity_response: SizedFilePin
    font_identity_binary_path: str
    font_identity_binary_sha256: str
    link_captures: list[FilePin]
