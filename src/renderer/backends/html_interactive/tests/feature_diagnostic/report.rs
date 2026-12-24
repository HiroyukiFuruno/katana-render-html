use super::contract::{CatalogCapture, CatalogOperation, CatalogReportEvidence, FeatureRequest};
use super::fingerprint::{digest, html_hash, is_sha256};
use serde_json::json;
use std::fs;

pub(super) fn build_catalog_report(
    request: &FeatureRequest,
    html: &str,
    operation: &CatalogOperation,
    capture: CatalogCapture,
    details: CatalogReportEvidence,
) -> serde_json::Value {
    let capture_complete = catalog_capture_is_complete(&capture, request, &details.target_visible);
    let status_observed = catalog_evidence_is_observed(
        details.observed.is_some(),
        details.resource_inventory.complete,
        details.font_audit_complete,
        capture_complete,
    );
    let status = if status_observed {
        "observed"
    } else {
        "unknown"
    };
    let mut report = catalog_report_envelope(request, html, operation, &capture, &details, status);
    apply_catalog_report_status(&mut report, &details, status_observed);
    report
}

fn apply_catalog_report_status(
    report: &mut serde_json::Value,
    details: &CatalogReportEvidence,
    status_observed: bool,
) {
    if status_observed {
        if let Some(mut observed) = details.observed.clone() {
            if let Some(object) = observed.as_object_mut() {
                object.insert("status".to_owned(), json!("observed"));
            }
            report["operationEvidence"] = observed;
        }
    } else {
        report["unknownReason"] = json!(&details.reason);
        report["operationEvidence"]["reason"] = json!(&details.reason);
        if let Some(diagnostic) = &details.diagnostic {
            report["diagnosticOperationEvidence"] = diagnostic.clone();
        }
    }
    if !status_observed && let Some(observed) = details.observed.as_ref() {
        report["observedOperationEvidence"] = observed.clone();
    }
}

fn catalog_report_envelope(
    request: &FeatureRequest,
    html: &str,
    operation: &CatalogOperation,
    capture: &CatalogCapture,
    details: &CatalogReportEvidence,
    status: &str,
) -> serde_json::Value {
    let operation_evidence = json!({"schema":"krr-html84-operation-evidence-v1","kind":operation.operation_kind,"status":status});
    json!({
        "schema":"krr-html84-raw-condition-v1", "conditionId":operation.condition_id,
        "status":status,
        "caseId":operation.case_id,"boundaryState":operation.boundary_state,
        "operationKind":operation.operation_kind,"htmlSha256":html_hash(html),
        "executionNonce":request.nonce,"binarySha256":&capture.binary_sha256,
        "state":&capture.state,"capturePath":&capture.capture,"captureSha256":&capture.capture_sha256,
        "viewport":{"width":request.width,"height":request.height,"scale":operation.viewport.scale},
        "geometry":&capture.geometry,"operationEvidence":operation_evidence,"frame":&capture.frame,
        "targetVisible":&details.target_visible,"resourceProvenance":{"inventoryComplete":details.resource_inventory.complete,"requests":&details.resource_inventory.requests},
        "fontProvenance":&details.fonts
    })
}

fn catalog_capture_is_complete(
    capture: &CatalogCapture,
    request: &FeatureRequest,
    target_visible: &serde_json::Value,
) -> bool {
    capture.capture.is_file()
        && fs::read(&capture.capture)
            .ok()
            .is_some_and(|bytes| digest(&bytes) == capture.capture_sha256)
        && is_sha256(&capture.capture_sha256)
        && capture.binary_sha256 == request.binary_sha
        && is_sha256(&capture.binary_sha256)
        && target_visible.as_bool() == Some(true)
        && catalog_frame_is_complete(&capture.frame)
        && capture.geometry.as_array().is_some_and(|items| {
            !items.is_empty() && items.iter().all(catalog_geometry_is_complete)
        })
}

pub(super) fn catalog_frame_is_complete(frame: &serde_json::Value) -> bool {
    frame
        .get("generation")
        .and_then(serde_json::Value::as_u64)
        .is_some_and(|value| value > 0)
        && frame
            .get("contentHeight")
            .and_then(serde_json::Value::as_f64)
            .is_some_and(f64::is_finite)
        && frame
            .get("scrollY")
            .and_then(serde_json::Value::as_f64)
            .is_some_and(|value| value.is_finite() && value >= 0.0)
}

fn catalog_geometry_is_complete(geometry: &serde_json::Value) -> bool {
    geometry
        .get("nodeId")
        .and_then(serde_json::Value::as_u64)
        .is_some_and(|value| value > 0)
        && ["x", "y", "width", "height"].iter().all(|key| {
            geometry
                .get(*key)
                .and_then(serde_json::Value::as_f64)
                .is_some_and(f64::is_finite)
        })
        && geometry
            .get("width")
            .and_then(serde_json::Value::as_f64)
            .is_some_and(|value| value > 0.0)
        && geometry
            .get("height")
            .and_then(serde_json::Value::as_f64)
            .is_some_and(|value| value > 0.0)
}

pub(super) fn catalog_evidence_is_observed(
    operation_observed: bool,
    resources_complete: bool,
    fonts_complete: bool,
    capture_complete: bool,
) -> bool {
    operation_observed && resources_complete && fonts_complete && capture_complete
}
