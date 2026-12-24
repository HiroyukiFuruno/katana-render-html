use super::super::super::HtmlInteractiveSession;
use super::super::support::{TestResult, to_string};
use super::contract::FeatureRequest;
use super::fingerprint::{digest, html_hash};
use serde_json::json;
use sha2::{Digest, Sha256};
use std::fs;
use std::path::PathBuf;

pub(super) fn write_feature_report(
    request: &FeatureRequest,
    html: &str,
    session: &mut HtmlInteractiveSession,
    initial_frame_font_audit: serde_json::Value,
) -> TestResult {
    let mut report = observe_feature_report(request, html, session)?;
    attach_initial_frame_font_audit(&mut report, initial_frame_font_audit);
    validate_feature_source_pin(request)?;
    persist_feature_report(request, &report)
}

fn observe_feature_report(
    request: &FeatureRequest,
    html: &str,
    session: &mut HtmlInteractiveSession,
) -> TestResult<serde_json::Value> {
    let state = session
        .runtime
        .observe_feature_state(&request.expression)
        .map_err(to_string)?;
    let frame = session
        .latest_frame()
        .ok_or("missing post-operation frame")?;
    let capture = request.output.with_extension("png");
    let capture_sha256 = save_feature_capture(request, frame, &capture)?;
    Ok(feature_report(
        request,
        html,
        state,
        capture,
        capture_sha256,
        &session.hit_targets,
    ))
}

pub(super) fn validate_feature_source_pin(request: &FeatureRequest) -> TestResult {
    if digest(&fs::read(&request.input).map_err(to_string)?) != request.source_sha256 {
        return Err("fixture source changed during feature observation".into());
    }
    Ok(())
}

fn persist_feature_report(request: &FeatureRequest, report: &serde_json::Value) -> TestResult {
    fs::write(
        &request.output,
        serde_json::to_vec_pretty(report).map_err(to_string)?,
    )
    .map_err(to_string)
}

pub(super) fn attach_initial_frame_font_audit(
    report: &mut serde_json::Value,
    initial_frame_font_audit: serde_json::Value,
) {
    report["initialFrameFontAudit"] = initial_frame_font_audit;
}

pub(super) fn save_feature_capture(
    request: &FeatureRequest,
    frame: &crate::renderer::backends::html_browser::HtmlBrowserFrame,
    capture: &PathBuf,
) -> TestResult<String> {
    image::save_buffer_with_format(
        capture,
        &frame.pixels,
        request.width,
        request.height,
        image::ColorType::Rgba8,
        image::ImageFormat::Png,
    )
    .map_err(to_string)?;
    Ok(Sha256::digest(fs::read(capture).map_err(to_string)?)
        .iter()
        .map(|byte| format!("{byte:02x}"))
        .collect())
}

pub(super) fn feature_report(
    request: &FeatureRequest,
    html: &str,
    state: serde_json::Value,
    capture: PathBuf,
    capture_sha256: String,
    targets: &[super::super::super::types::HitTarget],
) -> serde_json::Value {
    let geometry = targets
        .iter()
        .map(|target| {
            json!({
                "nodeId": target.node_id,
                "x": target.x,
                "y": target.y,
                "width": target.width,
                "height": target.height,
            })
        })
        .collect::<Vec<_>>();
    json!({"htmlSha256": html_hash(html), "executionNonce": request.nonce, "binarySha256": request.binary_sha, "caseId": request.case_id, "state": state, "capturePath": capture, "captureSha256": capture_sha256, "viewport": {"width": request.width, "height": request.height, "scale": 1}, "geometry": geometry})
}
