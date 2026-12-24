use super::font_audit::audit_drop_count;
use super::font_frames::catalog_font_audit_complete;

pub(super) fn catalog_unknown_reason(
    evidence: &serde_json::Value,
    font_audit: &serde_json::Value,
    fonts: &serde_json::Value,
    resources: &crate::renderer::backends::html_subresources::resource_audit::Inventory,
) -> String {
    let mut reason = operation_unknown_reason(evidence);
    if !resources.complete {
        reason.push_str("; resource inventory incomplete");
        if !resources.reason.is_empty() {
            reason.push_str(": ");
            reason.push_str(&resources.reason);
        }
    }
    append_font_audit_summary(&mut reason, font_audit);
    if !catalog_font_audit_complete(font_audit, fonts) {
        reason
            .push_str("; actual font audit is incomplete or has unverified physical face records");
    }
    reason
}

fn operation_unknown_reason(evidence: &serde_json::Value) -> String {
    if evidence["status"] == "unknown" {
        return evidence["reason"]
            .as_str()
            .unwrap_or("operation evidence is unsupported")
            .to_owned();
    }
    "operation or source-provenance evidence is incomplete".to_owned()
}

fn append_font_audit_summary(reason: &mut String, font_audit: &serde_json::Value) {
    let errors = font_audit_errors(font_audit);
    let dropped = audit_drop_count(font_audit);
    reason.push_str(&format!(
        "; actual font audit dropped={dropped}, errors=[{errors}]"
    ));
}

fn font_audit_errors(font_audit: &serde_json::Value) -> String {
    match font_audit
        .get("errors")
        .and_then(serde_json::Value::as_array)
    {
        Some(errors) => errors
            .iter()
            .filter_map(serde_json::Value::as_str)
            .collect::<Vec<_>>()
            .join(" | "),
        None => String::new(),
    }
}
