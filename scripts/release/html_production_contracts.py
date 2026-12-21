from __future__ import annotations

from typing import TypedDict

import verify_html_performance_evidence as gate
from html_production_catalog_types import Viewport
from html_production_pins import FilePin, SizedFilePin
from html_production_provenance_types import ArmPin, Provenance


class _ExpectedFields(TypedDict):
    fixture_sha256: str
    operation_plan_sha256: str
    operation: str
    expected_dom_state_sha256: str
    viewport: Viewport
    provenance: Provenance
    arms: dict[str, ArmPin]
    reportPins: list[FilePin]
    operationPlanRef: FilePin
    domStateRef: FilePin


class ExpectedPerformance(_ExpectedFields, total=False):
    sourcePair: gate.JsonObject
    endpointRefs: dict[str, FilePin]
    catalogCondition: gate.JsonObject
    operationEvidenceRef: FilePin
    catalogManifestRef: FilePin
    catalogPlanRef: FilePin
    chromeCaptureRef: SizedFilePin
    chromeReceiptRef: SizedFilePin
    catalogCaptureValidationRef: FilePin
    fontIdentityRequestRef: SizedFilePin
    fontIdentityResponseRef: SizedFilePin
    fontIdentityProbeBinary: FilePin
    catalogBinaryProofRef: FilePin
    catalogBuildReportRef: FilePin
    catalogCaptureBinaryRef: FilePin
    catalogCurrentBuildReportRef: FilePin
    referenceParent: gate.JsonObject
    memoryRetentionRef: FilePin
    fixedReferenceRef: FilePin
