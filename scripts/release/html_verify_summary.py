from __future__ import annotations

from html_verify_contracts import SourceContract
from html_verify_fields import JsonObject


def _validated_attempt_summary(
    expected: JsonObject, source: SourceContract, comparison_status: str,
    candidate_samples: int | None = None,
    sample_records: int | None = None,
    phase_records: int | None = None,
) -> JsonObject:
    summary: JsonObject = {
        "viewport": expected["viewport"], "source": source,
        "fixture": expected["fixture_sha256"], "operation": expected["operation"],
        "plan": expected["operation_plan_sha256"],
        "dom": expected["expected_dom_state_sha256"],
        "provenance": expected["provenance"], "arms": expected["arms"],
        "comparisonStatus": comparison_status,
    }
    if candidate_samples is not None:
        summary["candidateSamples"] = candidate_samples
    if sample_records is not None:
        summary["sampleRecords"] = sample_records
    if phase_records is not None:
        summary["phaseRecords"] = phase_records
    catalog_keys = (
        "catalogCondition", "catalogManifestRef", "catalogPlanRef",
        "operationEvidenceRef", "catalogCaptureValidationRef",
        "catalogBinaryProofRef", "catalogBuildReportRef", "catalogCaptureBinaryRef",
        "catalogCurrentBuildReportRef", "chromeCaptureRef", "chromeReceiptRef",
        "fontIdentityRequestRef", "fontIdentityResponseRef", "fontIdentityProbeBinary",
    )
    for key in catalog_keys:
        if key in expected:
            summary[key] = expected[key]
    return summary
