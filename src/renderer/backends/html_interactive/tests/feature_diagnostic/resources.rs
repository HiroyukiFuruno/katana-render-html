use super::super::super::HtmlInteractiveSession;
use super::super::support::{TestResult, to_string};
use super::contract::{CatalogOperation, FeatureRequest, OperationTrace};
use super::evidence::mark_operation_unknown;
use super::script_events::observe_event_state;
use serde_json::json;
use std::path::PathBuf;

pub(super) fn apply_mutation_observation(
    session: &mut HtmlInteractiveSession,
    request: &FeatureRequest,
    before: &serde_json::Value,
    trace: &mut OperationTrace,
) -> TestResult {
    let settled = observe_event_state(session, request)?;
    record_mutation_observation(trace, before, &settled);
    Ok(())
}

fn record_mutation_observation(
    trace: &mut OperationTrace,
    before: &serde_json::Value,
    settled: &serde_json::Value,
) {
    let state_text = before
        .as_str()
        .map(str::to_owned)
        .unwrap_or_else(|| before.to_string());
    let verified = ["mutation", "resize", "intersection"]
        .iter()
        .all(|event| state_text.contains(event));
    if verified {
        trace
            .extra
            .insert("delivery".into(), json!("session-load-settled"));
        trace.steps.push(json!({"kind":"session-load-settled-observer-state","stateBefore":before,"stateAfter":settled}));
    } else {
        trace
            .extra
            .insert("delivery".into(), json!("session-load-observation"));
        trace.steps.push(json!({"kind":"session-load-observer-state-observation","stateBefore":before,"stateAfter":settled,"fixtureStateVerified":false}));
        mark_operation_unknown(
            trace,
            "The settled session-load state does not expose the mutation, resize, and intersection delivery records",
        );
    }
}

pub(super) fn apply_resource_settled_observation(
    session: &mut HtmlInteractiveSession,
    operation: &CatalogOperation,
    request: &FeatureRequest,
    before: &serde_json::Value,
    trace: &mut OperationTrace,
) -> TestResult {
    let expected = expected_resource_state(session, operation, request)?;
    let after = observe_event_state(session, request)?;
    record_resource_observation(trace, before, &after, expected.as_ref());
    Ok(())
}

fn record_resource_observation(
    trace: &mut OperationTrace,
    before: &serde_json::Value,
    after: &serde_json::Value,
    expected: Option<&serde_json::Value>,
) {
    let Some(expected) = expected else {
        record_unknown_resource_state(trace, before, after, None);
        mark_operation_unknown(
            trace,
            "Resource settlement is not bound to the catalog fixture",
        );
        return;
    };
    if resource_state_matches_fixture(before, after, expected) {
        trace
            .extra
            .insert("delivery".into(), json!("session-load-settled"));
        trace.steps.push(json!({"kind":"session-load-settled-resource-state","stateBefore":before,"stateAfter":after}));
    } else {
        record_unknown_resource_state(trace, before, after, Some(expected));
        mark_operation_unknown(
            trace,
            "Resource and font-ready state did not settle to the pinned fixture state",
        );
    }
}

fn record_unknown_resource_state(
    trace: &mut OperationTrace,
    before: &serde_json::Value,
    after: &serde_json::Value,
    expected: Option<&serde_json::Value>,
) {
    trace
        .extra
        .insert("delivery".into(), json!("session-load-observation"));
    trace.steps.push(json!({"kind":"session-load-resource-state-observation","stateBefore":before,"stateAfter":after,"expectedState":expected,"fixtureStateVerified":false}));
}

fn expected_resource_state(
    session: &mut HtmlInteractiveSession,
    operation: &CatalogOperation,
    request: &FeatureRequest,
) -> TestResult<Option<serde_json::Value>> {
    if operation.case_id != "resources"
        || operation.boundary_state != "expected-state"
        || operation.operation_kind != "script-await-resource-font"
        || request.case_id != "resources"
        || !is_pinned_resource_fixture(request)?
    {
        return Ok(None);
    }
    session
        .runtime
        .observe_feature_state("JSON.parse(document.querySelector('#expected-state').textContent)")
        .map(Some)
        .map_err(to_string)
}

fn is_pinned_resource_fixture(request: &FeatureRequest) -> TestResult<bool> {
    let fixture = PathBuf::from(env!("CARGO_MANIFEST_DIR"))
        .join("tests/fixtures/html/aspects/script-resources.html")
        .canonicalize()
        .map_err(to_string)?;
    Ok(request.input == fixture)
}

pub(super) fn resource_state_matches_fixture(
    before: &serde_json::Value,
    after: &serde_json::Value,
    expected: &serde_json::Value,
) -> bool {
    before == expected && after == expected
}
