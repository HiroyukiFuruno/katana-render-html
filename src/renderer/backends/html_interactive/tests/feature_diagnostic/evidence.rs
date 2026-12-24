use super::super::super::HtmlInteractiveSession;
use super::super::support::{TestResult, to_string};
use super::contract::{CatalogOperation, FeatureRequest, OperationStart, OperationTrace};
use super::fingerprint::digest;
use serde_json::json;
use std::fs;

pub(super) fn mark_operation_unknown(trace: &mut OperationTrace, reason: &str) {
    trace.extra.insert("status".into(), json!("unknown"));
    trace.extra.insert("unknownReason".into(), json!(reason));
}

pub(super) fn add_navigation_result(
    session: &mut HtmlInteractiveSession,
    operation: &CatalogOperation,
    hash_before: &str,
    extra: &mut serde_json::Map<String, serde_json::Value>,
) -> TestResult {
    if operation.operation_kind == "navigation-pointer-click" {
        add_single_navigation_result(session, hash_before, extra)?;
    }
    Ok(())
}

fn add_single_navigation_result(
    session: &mut HtmlInteractiveSession,
    hash_before: &str,
    extra: &mut serde_json::Map<String, serde_json::Value>,
) -> TestResult {
    let hash_after = current_location_hash(session);
    let destination_id = hash_after
        .strip_prefix('#')
        .and_then(|id| session.runtime.node_for_element_id(id))
        .map(|id| id.0)
        .ok_or("navigation destination target is missing")?;
    let destination = session
        .element_boxes
        .iter()
        .find(|item| item.node_id == destination_id)
        .ok_or("navigation destination has no actual layout box")?;
    let frame = session
        .latest_frame()
        .ok_or("navigation destination frame is missing")?;
    let visible = destination.width > 0.0
        && destination.height > 0.0
        && destination.y < frame.scroll_y + frame.viewport.logical_height()
        && destination.y + destination.height > frame.scroll_y;
    extra.insert("hashBefore".into(), json!(hash_before));
    extra.insert("hashAfter".into(), json!(hash_after));
    extra.insert("destination".into(), json!(hash_after));
    extra.insert("destinationTarget".into(), json!({"selector":format!("#{}",hash_after.trim_start_matches('#')),"nodeId":destination_id,"visible":visible,"scrollY":frame.scroll_y}));
    Ok(())
}

pub(super) fn validate_source_unchanged(request: &FeatureRequest) -> TestResult {
    let source_hash_after = digest(&fs::read(&request.input).map_err(to_string)?);
    if request.source_sha256 != source_hash_after {
        return Err("fixture source changed during catalog observation".into());
    }
    Ok(())
}

pub(super) fn build_operation_evidence(
    operation: &CatalogOperation,
    request: &FeatureRequest,
    start: OperationStart,
    before: serde_json::Value,
    after: serde_json::Value,
    post_frame: serde_json::Value,
    mut trace: OperationTrace,
) -> TestResult<serde_json::Value> {
    let mut evidence = json!({
        "schema":"krr-html84-operation-evidence-v1", "kind":operation.operation_kind,
        "sourceSha256Before":request.source_sha256, "sourceSha256After":request.source_sha256,
        "preFrame":start.pre_frame, "postFrame":post_frame,
        "target":{"selector":start.selector.as_deref(), "nodeId":start.target_id, "visible":start.target_visible},
        "state":{"before":before,"after":after}, "steps":trace.steps,
        "delivery":"session-load"
    });
    let object = evidence
        .as_object_mut()
        .ok_or("invalid operation evidence object")?;
    object.extend(std::mem::take(&mut trace.extra));
    set_operation_evidence_status(object);
    Ok(evidence)
}

fn set_operation_evidence_status(object: &mut serde_json::Map<String, serde_json::Value>) {
    if object.get("status").and_then(serde_json::Value::as_str) == Some("unknown") {
        let reason = object
            .get("unknownReason")
            .and_then(serde_json::Value::as_str)
            .unwrap_or("operation is unsupported")
            .to_owned();
        object.insert("reason".into(), json!(reason));
    } else {
        object.insert("status".into(), json!("observed"));
    }
}

pub(super) fn current_location_hash(session: &HtmlInteractiveSession) -> String {
    match session.source.origin.url().fragment() {
        Some(fragment) => format!("#{fragment}"),
        None => String::new(),
    }
}
