use super::super::support::{TestResult, to_string};
use super::contract::{CatalogCapture, CatalogReportEvidence, FeatureRequest};
use super::fingerprint::digest;
use super::operation_fixtures::{all_toc_operation, async_operation, async_request};
use super::operation_proof::{diagnostic_operation_evidence, observed_operation_evidence};
use super::report::build_catalog_report;
use serde_json::json;
use std::path::PathBuf;

#[test]
fn catalog_report_is_observed_only_with_complete_passive_audits() -> TestResult {
    let (root, capture_path) = catalog_report_capture_file()?;
    let report = catalog_report_fixture(&capture_path, true);
    assert_eq!(report["status"], "observed");
    assert_eq!(report["operationEvidence"]["status"], "observed");
    assert_eq!(report["resourceProvenance"]["inventoryComplete"], true);
    assert_eq!(report["resourceProvenance"]["requests"][0]["loaded"], true);

    let incomplete = catalog_report_fixture(&capture_path, false);
    assert_eq!(incomplete["status"], "unknown");
    assert_eq!(incomplete["operationEvidence"]["status"], "unknown");
    assert_eq!(
        incomplete["observedOperationEvidence"],
        serde_json::json!({"kind":"observed"})
    );
    assert_eq!(incomplete["resourceProvenance"]["inventoryComplete"], false);
    std::fs::remove_dir_all(root).map_err(to_string)?;
    Ok(())
}

#[test]
fn unknown_timer_diagnostic_keeps_matching_state_without_acceptance() -> TestResult {
    let (root, capture_path) = catalog_report_capture_file()?;
    let mut request = async_request()?;
    request.binary_sha = digest(b"binary").to_owned();
    let operation = async_operation();
    let evidence = unknown_async_evidence(&request);
    let diagnostic = diagnostic_operation_evidence(&evidence, &operation, &request)
        .ok_or("bound unknown timer diagnostic was not preserved")?;
    assert!(observed_operation_evidence(&evidence, &operation, &request).is_none());
    let mut details = catalog_fixture_details(true);
    details.observed = None;
    details.diagnostic = Some(diagnostic);
    let report = build_catalog_report(
        &request,
        "<p/>",
        &operation,
        catalog_fixture_capture(&capture_path),
        details,
    );
    assert_unknown_timer_report(&report);
    std::fs::remove_dir_all(root).map_err(to_string)?;
    Ok(())
}

fn assert_unknown_timer_report(report: &serde_json::Value) {
    assert_eq!(report["status"], "unknown");
    assert_eq!(report["operationEvidence"]["status"], "unknown");
    assert_eq!(report["diagnosticOperationEvidence"]["status"], "unknown");
    assert_eq!(
        report["diagnosticOperationEvidence"]["state"]["before"],
        "microtask>ready>timer"
    );
    assert_eq!(
        report["diagnosticOperationEvidence"]["steps"][0]["timerRan"],
        false
    );
}

fn unknown_async_evidence(request: &FeatureRequest) -> serde_json::Value {
    let state = "microtask>ready>timer";
    json!({
        "schema":"krr-html84-operation-evidence-v1", "kind":"script-await-timer-microtask",
        "status":"unknown", "unknownReason":"timer delivery remains unverified",
        "reason":"timer delivery remains unverified",
        "sourceSha256Before":request.source_sha256, "sourceSha256After":request.source_sha256,
        "preFrame":{"generation":1,"contentHeight":100,"scrollY":0},
        "postFrame":{"generation":2,"contentHeight":100,"scrollY":0},
        "target":{"selector":null,"nodeId":1,"visible":true},
        "state":{"before":state,"after":state}, "delivery":"session-load-settled",
        "steps":[{"kind":"host-time-advance","elapsedMs":0.0,"timerRan":false,
            "microtaskCheckpoint":"runtime-advance-timers","stateBefore":state,
            "stateAfter":state,"fixtureStateVerified":false}]
    })
}

fn catalog_report_fixture(
    capture_path: &std::path::Path,
    resources_complete: bool,
) -> serde_json::Value {
    let request = catalog_report_request();
    let operation = all_toc_operation(".sidebar .toc-item[href^='#']");
    let capture = catalog_fixture_capture(capture_path);
    let details = catalog_fixture_details(resources_complete);
    build_catalog_report(&request, "<p/>", &operation, capture, details)
}

fn catalog_report_capture_file() -> TestResult<(PathBuf, PathBuf)> {
    let root = std::env::temp_dir().join(format!(
        "krr-catalog-writer-{}-{}",
        std::process::id(),
        std::time::SystemTime::now()
            .duration_since(std::time::UNIX_EPOCH)
            .map_err(to_string)?
            .as_nanos()
    ));
    std::fs::create_dir(&root).map_err(to_string)?;
    let capture = root.join("capture.png");
    std::fs::write(&capture, b"capture").map_err(to_string)?;
    Ok((root, capture))
}

fn catalog_report_request() -> FeatureRequest {
    FeatureRequest {
        input: std::path::PathBuf::from("fixture.html"),
        source_sha256: "html-sha".to_owned(),
        expression: "true".to_owned(),
        case_id: "case".to_owned(),
        nonce: "nonce".to_owned(),
        binary_sha: digest(b"binary").to_owned(),
        output: std::path::PathBuf::from("report.json"),
        width: 320,
        height: 240,
        operation: None,
    }
}

fn catalog_fixture_capture(capture_path: &std::path::Path) -> CatalogCapture {
    CatalogCapture {
        state: serde_json::json!({"state":"after"}),
        frame: serde_json::json!({"generation":2,"contentHeight":240,"scrollY":0}),
        capture: capture_path.to_owned(),
        capture_sha256: digest(b"capture"),
        geometry: serde_json::json!([{"nodeId":1,"x":0,"y":0,"width":10,"height":10}]),
        binary_sha256: digest(b"binary"),
    }
}

fn catalog_fixture_details(resources_complete: bool) -> CatalogReportEvidence {
    CatalogReportEvidence {
        fonts: serde_json::json!([{"family":"fixture","source":"file","filePath":"/fixture.ttf","faceIndex":0,"fileSha256":"font-sha","scope":"capture","selected":true,"fileBytesVerified":true}]),
        resource_inventory:
            crate::renderer::backends::html_subresources::resource_audit::Inventory {
                complete: resources_complete,
                requests: serde_json::json!([{"url":"file:///fixture.css","bodyPath":"/fixture.css","bytesSha256":"resource-sha","loaded":true}]),
                reason: if resources_complete {
                    String::new()
                } else {
                    "fixture read failed".to_owned()
                },
            },
        font_audit_complete: true,
        reason: "fixture audit reason".to_owned(),
        observed: Some(serde_json::json!({"kind":"observed"})),
        diagnostic: None,
        target_visible: serde_json::json!(true),
    }
}
