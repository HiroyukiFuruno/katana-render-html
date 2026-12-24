use serde::Deserialize;
use std::path::PathBuf;

pub(super) const MAX_JS_SAFE_INTEGER: u64 = 9_007_199_254_740_991;

#[derive(Debug, Deserialize)]
#[serde(deny_unknown_fields)]
pub(super) struct CatalogOperation {
    pub(super) schema: String,
    #[serde(rename = "conditionId")]
    pub(super) condition_id: String,
    #[serde(rename = "caseId")]
    pub(super) case_id: String,
    #[serde(rename = "boundaryState")]
    pub(super) boundary_state: String,
    #[serde(rename = "operationKind")]
    pub(super) operation_kind: String,
    #[serde(rename = "targetSelector")]
    pub(super) target_selector: Option<String>,
    pub(super) viewport: CatalogViewport,
}

#[derive(Debug, Deserialize)]
#[serde(deny_unknown_fields)]
pub(super) struct CatalogViewport {
    pub(super) width: u32,
    pub(super) height: u32,
    pub(super) scale: f32,
}

pub(super) struct FeatureRequest {
    pub(super) input: PathBuf,
    pub(super) source_sha256: String,
    pub(super) expression: String,
    pub(super) case_id: String,
    pub(super) nonce: String,
    pub(super) binary_sha: String,
    pub(super) output: PathBuf,
    pub(super) width: u32,
    pub(super) height: u32,
    pub(super) operation: Option<CatalogOperation>,
}

pub(super) struct OperationStart {
    pub(super) selector: Option<String>,
    pub(super) target_id: u64,
    pub(super) target_visible: bool,
    pub(super) pre_frame: serde_json::Value,
    pub(super) hash_before: String,
}

#[derive(Default)]
pub(super) struct OperationTrace {
    pub(super) steps: Vec<serde_json::Value>,
    pub(super) extra: serde_json::Map<String, serde_json::Value>,
}

pub(super) struct CatalogCapture {
    pub(super) state: serde_json::Value,
    pub(super) frame: serde_json::Value,
    pub(super) capture: PathBuf,
    pub(super) capture_sha256: String,
    pub(super) geometry: serde_json::Value,
    pub(super) binary_sha256: String,
}

pub(super) struct CatalogReportEvidence {
    pub(super) fonts: serde_json::Value,
    pub(super) resource_inventory:
        crate::renderer::backends::html_subresources::resource_audit::Inventory,
    pub(super) font_audit_complete: bool,
    pub(super) reason: String,
    pub(super) observed: Option<serde_json::Value>,
    pub(super) diagnostic: Option<serde_json::Value>,
    pub(super) target_visible: serde_json::Value,
}
