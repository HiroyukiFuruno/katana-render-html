use super::super::HtmlInteractiveSession;
use super::support::{TestResult, to_string};
use capture::write_catalog_feature_report;
use case_actions::apply_case_operation;
use contract::{CatalogOperation, FeatureRequest};
use feature_report::{validate_feature_source_pin, write_feature_report};
use font_audit::merge_font_audits;
use font_frames::{catalog_font_audit_complete, catalog_font_provenance};
use interaction::apply_catalog_operation;
use operation::{catalog_target, validate_operation_request};
use pointer::frame_metadata;
use serde_json::json;
use std::path::PathBuf;

#[path = "feature_diagnostic/audit_reason.rs"]
mod audit_reason;
#[path = "feature_diagnostic/audit_tests.rs"]
mod audit_tests;
#[path = "feature_diagnostic/capture.rs"]
mod capture;
#[path = "feature_diagnostic/case_actions.rs"]
mod case_actions;
#[path = "feature_diagnostic/child_process_tests.rs"]
mod child_process_tests;
#[path = "feature_diagnostic/contract.rs"]
mod contract;
#[path = "feature_diagnostic/evidence.rs"]
mod evidence;
#[path = "feature_diagnostic/feature_report.rs"]
mod feature_report;
#[path = "feature_diagnostic/feature_report_tests.rs"]
mod feature_report_tests;
#[path = "feature_diagnostic/fingerprint.rs"]
mod fingerprint;
#[path = "feature_diagnostic/font_audit.rs"]
mod font_audit;
#[path = "feature_diagnostic/font_frames.rs"]
mod font_frames;
#[path = "feature_diagnostic/font_records.rs"]
mod font_records;
#[path = "feature_diagnostic/font_source.rs"]
mod font_source;
#[path = "feature_diagnostic/input_events.rs"]
mod input_events;
#[path = "feature_diagnostic/interaction.rs"]
mod interaction;
#[path = "feature_diagnostic/interaction_tests.rs"]
mod interaction_tests;
#[path = "feature_diagnostic/layout_runs.rs"]
mod layout_runs;
#[path = "feature_diagnostic/operation.rs"]
mod operation;
#[path = "feature_diagnostic_operation_contract_tests.rs"]
mod operation_contract_tests;
#[path = "feature_diagnostic/operation_fixtures.rs"]
mod operation_fixtures;
#[path = "feature_diagnostic/operation_proof.rs"]
mod operation_proof;
#[path = "feature_diagnostic/operation_tests.rs"]
mod operation_tests;
#[path = "feature_diagnostic/pointer.rs"]
mod pointer;
#[path = "feature_diagnostic/report.rs"]
mod report;
#[path = "feature_diagnostic/report_tests.rs"]
mod report_tests;
#[path = "feature_diagnostic/request.rs"]
mod request;
#[path = "feature_diagnostic/resources.rs"]
mod resources;
#[path = "feature_diagnostic/script_events.rs"]
mod script_events;
#[path = "feature_diagnostic/timer_settlement_tests.rs"]
mod timer_settlement_tests;
#[path = "feature_diagnostic/timer_tests.rs"]
mod timer_tests;
#[path = "feature_diagnostic/timers.rs"]
mod timers;
#[path = "feature_diagnostic_writing_mode_geometry.rs"]
mod writing_mode_geometry;

#[cfg(test)]
pub(super) fn fixture_absolute_font_path() -> String {
    PathBuf::from(env!("CARGO_MANIFEST_DIR"))
        .join("assets/fonts/NotoSans-Regular.ttf")
        .to_string_lossy()
        .into_owned()
}

#[test]
fn writes_fixture_feature_state_interactive() -> TestResult {
    let Some(request) = FeatureRequest::read()? else {
        return Ok(());
    };
    let resource_audit = request.operation.as_ref().map(|_| {
        crate::renderer::backends::html_subresources::resource_audit::ResourceAuditScope::start()
    });
    let (mut session, html, font_audit) = request.session()?;
    write_interactive_request(&request, &html, &mut session, font_audit, resource_audit)
}

fn write_interactive_request(
    request: &FeatureRequest,
    html: &str,
    session: &mut HtmlInteractiveSession,
    font_audit: serde_json::Value,
    resource_audit: Option<
        crate::renderer::backends::html_subresources::resource_audit::ResourceAuditScope,
    >,
) -> TestResult {
    let Some(operation) = &request.operation else {
        apply_case_operation(session, &request.case_id)?;
        return write_feature_report(request, html, session, font_audit);
    };
    validate_operation_request(operation, request)?;
    let (evidence, _pre_frame, operation_audit) =
        capture_catalog_operation(session, operation, request)?;
    write_catalog_feature_report(
        request,
        html,
        session,
        operation,
        evidence,
        merge_font_audits(font_audit, operation_audit),
        resource_audit,
    )
}

fn capture_catalog_operation(
    session: &mut HtmlInteractiveSession,
    operation: &CatalogOperation,
    request: &FeatureRequest,
) -> TestResult<(serde_json::Value, serde_json::Value, serde_json::Value)> {
    let before = session
        .runtime
        .observe_feature_state(&request.expression)
        .map_err(to_string)?;
    let pre_frame = frame_metadata(session)?;
    let (evidence_result, operation_font_audit) =
        run_catalog_operation_audit(session, operation, request, before)?;
    Ok((evidence_result?, pre_frame, operation_font_audit))
}

#[cfg(target_os = "macos")]
fn run_catalog_operation_audit(
    session: &mut HtmlInteractiveSession,
    operation: &CatalogOperation,
    request: &FeatureRequest,
    before: serde_json::Value,
) -> TestResult<(TestResult<serde_json::Value>, serde_json::Value)> {
    crate::markdown::svg_rasterize::SvgRasterizeOps::with_actual_font_source_audit(|| {
        apply_catalog_operation(session, operation, request, before)
    })
    .map_err(to_string)
}

#[cfg(not(target_os = "macos"))]
fn run_catalog_operation_audit(
    session: &mut HtmlInteractiveSession,
    operation: &CatalogOperation,
    request: &FeatureRequest,
    before: serde_json::Value,
) -> TestResult<(TestResult<serde_json::Value>, serde_json::Value)> {
    Ok((
        apply_catalog_operation(session, operation, request, before),
        json!({"faces":[],"errors":["passive actual-source audit is available only in the macOS test runtime"],"dropped":0}),
    ))
}

#[cfg(test)]
#[path = "feature_diagnostic_final_font_frame_tests.rs"]
mod final_font_frame_tests;
