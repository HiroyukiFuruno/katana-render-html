use super::contract::FeatureRequest;
use super::feature_report::{attach_initial_frame_font_audit, feature_report};
use std::path::PathBuf;

#[test]
fn feature_report_preserves_state_provenance_and_empty_geometry() {
    let request = FeatureRequest {
        input: PathBuf::from("fixture.html"),
        source_sha256: String::new(),
        expression: "true".to_owned(),
        case_id: "input-state:empty".to_owned(),
        nonce: "nonce".to_owned(),
        binary_sha: "binary".to_owned(),
        output: PathBuf::from("report.json"),
        width: 320,
        height: 240,
        operation: None,
    };
    let report = feature_report(
        &request,
        "<html></html>",
        serde_json::json!({"state": "ok"}),
        PathBuf::from("capture.png"),
        "capture-sha".to_owned(),
        &[],
    );
    assert_eq!(report["caseId"], "input-state:empty");
    assert_eq!(report["viewport"]["width"], 320);
    assert_eq!(report["captureSha256"], "capture-sha");
    assert!(
        report["geometry"]
            .as_array()
            .is_some_and(|items| items.is_empty())
    );
}

#[test]
fn initial_frame_font_audit_is_attached_without_changing_existing_fields() {
    let mut report = serde_json::json!({
        "caseId": "input-state:empty",
        "geometry": [],
    });
    attach_initial_frame_font_audit(&mut report, serde_json::json!({"audit": "initial"}));
    assert_eq!(report["caseId"], "input-state:empty");
    assert_eq!(report["geometry"], serde_json::json!([]));
    assert_eq!(report["initialFrameFontAudit"]["audit"], "initial");
}
