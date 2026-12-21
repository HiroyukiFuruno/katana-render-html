use super::contract::{CatalogOperation, FeatureRequest};
use super::report::catalog_frame_is_complete;

pub(super) fn observed_operation_evidence(
    evidence: &serde_json::Value,
    operation: &CatalogOperation,
    request: &FeatureRequest,
) -> Option<serde_json::Value> {
    if !operation_evidence_matches_request(evidence, operation, request)? {
        return None;
    }
    let mut observed = evidence.clone();
    if let Some(object) = observed.as_object_mut() {
        object.remove("status");
        object.remove("unknownReason");
        object.remove("reason");
    }
    Some(observed)
}

pub(super) fn diagnostic_operation_evidence(
    evidence: &serde_json::Value,
    operation: &CatalogOperation,
    request: &FeatureRequest,
) -> Option<serde_json::Value> {
    let diagnostic_kind = matches!(
        operation.operation_kind.as_str(),
        "script-await-timer-microtask"
            | "script-await-mutation-delivery"
            | "script-await-resource-font"
    );
    if !diagnostic_kind
        || evidence.get("status")?.as_str() != Some("unknown")
        || !operation_evidence_identity_matches_request(evidence, operation, request)?
    {
        return None;
    }
    Some(evidence.clone())
}

fn operation_evidence_matches_request(
    evidence: &serde_json::Value,
    operation: &CatalogOperation,
    request: &FeatureRequest,
) -> Option<bool> {
    if evidence.get("status")?.as_str() != Some("observed")
        || !operation_evidence_identity_matches_request(evidence, operation, request)?
    {
        return Some(false);
    }
    let target = evidence.get("target")?;
    let pre_frame = evidence.get("preFrame")?;
    let post_frame = evidence.get("postFrame")?;
    let state = evidence.get("state")?;
    Some(
        target["visible"] == true
            && target["nodeId"]
                .as_u64()
                .is_some_and(|node_id| node_id != 0)
            && !operation
                .target_selector
                .as_ref()
                .is_some_and(|selector| target["selector"] != selector.as_str())
            && catalog_frame_is_complete(pre_frame)
            && catalog_frame_is_complete(post_frame)
            && state.get("before").is_some()
            && state.get("after").is_some(),
    )
}

fn operation_evidence_identity_matches_request(
    evidence: &serde_json::Value,
    operation: &CatalogOperation,
    request: &FeatureRequest,
) -> Option<bool> {
    Some(
        evidence["schema"] == "krr-html84-operation-evidence-v1"
            && evidence["kind"] == operation.operation_kind
            && evidence["sourceSha256Before"] == request.source_sha256
            && evidence["sourceSha256After"] == request.source_sha256,
    )
}
