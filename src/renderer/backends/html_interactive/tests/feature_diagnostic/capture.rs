use super::super::super::HtmlInteractiveSession;
use super::super::support::{TestResult, to_string};
use super::audit_reason::catalog_unknown_reason;
use super::contract::{CatalogCapture, CatalogOperation, CatalogReportEvidence, FeatureRequest};
use super::evidence::validate_source_unchanged;
use super::feature_report::save_feature_capture;
use super::fingerprint::current_feature_binary_sha;
use super::font_frames::{catalog_font_audit_complete, catalog_font_provenance};
use super::operation_proof::{diagnostic_operation_evidence, observed_operation_evidence};
use super::pointer::frame_metadata;
use super::report::build_catalog_report;
use serde_json::json;
use std::fs;
use std::path::PathBuf;

pub(super) fn write_catalog_feature_report(
    request: &FeatureRequest,
    html: &str,
    session: &mut HtmlInteractiveSession,
    operation: &CatalogOperation,
    evidence: serde_json::Value,
    font_audit: serde_json::Value,
    resource_audit: Option<
        crate::renderer::backends::html_subresources::resource_audit::ResourceAuditScope,
    >,
) -> TestResult {
    let capture = collect_catalog_capture(request, session, &evidence)?;
    let resource_inventory = resource_audit
        .ok_or("catalog resource audit scope is missing")?
        .finish(&request.output.with_extension("resource-bodies"))?;
    let details = catalog_report_details(
        &evidence,
        operation,
        request,
        font_audit,
        resource_inventory,
    );
    let report = build_catalog_report(request, html, operation, capture, details);
    write_catalog_report(request, report)
}

fn catalog_report_details(
    evidence: &serde_json::Value,
    operation: &CatalogOperation,
    request: &FeatureRequest,
    font_audit: serde_json::Value,
    resource_inventory: crate::renderer::backends::html_subresources::resource_audit::Inventory,
) -> CatalogReportEvidence {
    let fonts = catalog_font_provenance(&font_audit);
    let observed = observed_operation_evidence(evidence, operation, request);
    let diagnostic = diagnostic_operation_evidence(evidence, operation, request);
    let font_audit_complete = catalog_font_audit_complete(&font_audit, &fonts);
    let reason = catalog_unknown_reason(evidence, &font_audit, &fonts, &resource_inventory);
    CatalogReportEvidence {
        fonts,
        resource_inventory,
        font_audit_complete,
        reason,
        observed,
        diagnostic,
        target_visible: evidence["target"]["visible"].clone(),
    }
}

fn collect_catalog_capture(
    request: &FeatureRequest,
    session: &mut HtmlInteractiveSession,
    evidence: &serde_json::Value,
) -> TestResult<CatalogCapture> {
    let (state, capture, capture_sha256) = capture_catalog_frame(request, session)?;
    let node_id = evidence["target"]["nodeId"]
        .as_u64()
        .ok_or("catalog target evidence is missing a numeric nodeId")?;
    let geometry = catalog_target_geometry(session, node_id);
    let binary_sha256 = current_feature_binary_sha()?;
    if binary_sha256 != request.binary_sha {
        return Err("current feature executable changed during observation".into());
    }
    Ok(CatalogCapture {
        state,
        frame: frame_metadata(session)?,
        capture,
        capture_sha256,
        geometry,
        binary_sha256,
    })
}

fn capture_catalog_frame(
    request: &FeatureRequest,
    session: &mut HtmlInteractiveSession,
) -> TestResult<(serde_json::Value, PathBuf, String)> {
    let state = session
        .runtime
        .observe_feature_state(&request.expression)
        .map_err(to_string)?;
    let frame = session
        .latest_frame()
        .ok_or("missing post-operation frame")?;
    let capture = request.output.with_extension("png");
    let capture_sha256 = save_feature_capture(request, frame, &capture)?;
    Ok((state, capture, capture_sha256))
}

fn catalog_target_geometry(session: &HtmlInteractiveSession, node_id: u64) -> serde_json::Value {
    let boxes = session.element_boxes.iter().filter(|item| item.node_id == node_id)
        .map(|item| json!({"nodeId":item.node_id,"x":item.x,"y":item.y,"width":item.width,"height":item.height}))
        .collect::<Vec<_>>();
    json!(boxes)
}

fn write_catalog_report(request: &FeatureRequest, report: serde_json::Value) -> TestResult {
    validate_source_unchanged(request)?;
    fs::write(
        &request.output,
        serde_json::to_vec_pretty(&report).map_err(to_string)?,
    )
    .map_err(to_string)
}
