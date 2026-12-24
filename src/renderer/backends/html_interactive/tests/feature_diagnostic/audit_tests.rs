use super::super::support::TestResult;
use super::fixture_absolute_font_path;
use super::font_frames::{catalog_font_audit_complete, catalog_font_provenance};
use super::report::catalog_evidence_is_observed;
use serde_json::json;

#[test]
fn catalog_writer_requires_operation_resource_font_and_capture_evidence() -> TestResult {
    assert_catalog_evidence_matrix();
    assert_catalog_font_audit_contract()?;
    Ok(())
}

fn assert_catalog_evidence_matrix() {
    assert!(catalog_evidence_is_observed(true, true, true, true));
    assert!(!catalog_evidence_is_observed(false, true, true, true));
    assert!(!catalog_evidence_is_observed(true, false, true, true));
    assert!(!catalog_evidence_is_observed(true, true, false, true));
    assert!(!catalog_evidence_is_observed(true, true, true, false));
}

fn assert_catalog_font_audit_contract() -> TestResult {
    let complete_audit = complete_catalog_font_audit();
    assert_complete_catalog_font_audit(&complete_audit);
    assert_catalog_layout_runs_are_face_bound_and_preserved(&complete_audit)?;
    assert_invalid_catalog_font_audit(&complete_audit);
    assert_missing_drop_count_is_rejected(&complete_audit);
    Ok(())
}

fn assert_catalog_layout_runs_are_face_bound_and_preserved(
    audit: &serde_json::Value,
) -> TestResult {
    let mut audit = audit.clone();
    audit["finalGlyphTrees"][0]["faces"][0]["faceId"] = json!("face-0");
    audit["finalGlyphTrees"][0]["textSpans"] = json!([
        {"faces":[{"faceId":"face-0","glyphCount":2,
                     "effectiveVariations":[],"derivedAppliedDesignCoordinates":[],"normalizedCoords":[]}],
         "layoutVariations":[{"tag":"wght","value":700.0}]},
        {"faces":[{"faceId":"face-0","glyphCount":1,
                     "effectiveVariations":[],"derivedAppliedDesignCoordinates":[],"normalizedCoords":[]}],
         "layoutVariations":[{"tag":"wdth","value":90.0}]}
    ]);
    let records = catalog_font_provenance(&audit);
    let runs = records
        .get(0)
        .and_then(|record| record["layoutRuns"].as_array())
        .ok_or("layout runs")?;
    assert_eq!(runs.len(), 2);
    assert!(runs.iter().all(|run| run["faceId"] == "face-0"));
    assert_eq!(runs[0]["paintCall"], 1);
    assert_eq!(runs[1]["glyphCount"], 1);
    Ok(())
}

fn complete_catalog_font_audit() -> serde_json::Value {
    let source = json!({
        "kind":"File", "path":fixture_absolute_font_path(),
        "bytes_sha256":"aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa",
        "index":0, "families":["Example"]
    });
    json!({
        "faces":[source.clone()], "errors":[], "dropped":0,
        "finalGlyphTrees":[{"paintCall":1,"treePath":"root","faces":[{
            "identity":"physical_verified", "glyphCount":3, "source":source
        }]}],
        "finalGlyphErrors":[], "finalGlyphDropped":0, "finalGlyphPaintCalls":1
    })
}

fn assert_complete_catalog_font_audit(audit: &serde_json::Value) {
    let physical = catalog_font_provenance(audit);
    assert!(catalog_font_audit_complete(audit, &physical));
}

fn assert_invalid_catalog_font_audit(audit: &serde_json::Value) {
    let mut incomplete = audit.clone();
    incomplete["faces"][0]["bytes_sha256"] = json!("bad");
    let physical = catalog_font_provenance(&incomplete);
    assert!(!catalog_font_audit_complete(&incomplete, &physical));
}

fn assert_missing_drop_count_is_rejected(audit: &serde_json::Value) {
    let mut missing = audit.clone();
    if let Some(object) = missing.as_object_mut() {
        object.remove("dropped");
    }
    let physical = catalog_font_provenance(&missing);
    assert!(!catalog_font_audit_complete(&missing, &physical));
}
