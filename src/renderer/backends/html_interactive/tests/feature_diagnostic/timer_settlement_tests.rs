use super::contract::{CatalogOperation, FeatureRequest};
use super::fingerprint::digest;
use super::operation_fixtures::{ASYNC_FIXTURE, async_operation, async_request};
use super::timers::{
    ASYNC_FIXTURE_EXPECTED_STATE, ASYNC_FIXTURE_SHA256, async_timer_state_matches,
    is_pinned_async_timer_operation,
};
use std::path::PathBuf;

#[test]
fn async_timer_state_requires_execution_or_exact_startup_settlement() {
    let initial = serde_json::json!("initial");
    let expected = serde_json::json!(ASYNC_FIXTURE_EXPECTED_STATE);
    assert!(async_timer_state_matches(
        true, &initial, &expected, &expected
    ));
    assert!(async_timer_state_matches(
        false, &expected, &expected, &expected
    ));
    assert!(!async_timer_state_matches(
        false, &initial, &initial, &expected
    ));
    assert!(!async_timer_state_matches(
        true, &initial, &initial, &expected
    ));
    assert!(!async_timer_state_matches(
        false, &expected, &initial, &expected
    ));
}

#[test]
fn startup_settlement_requires_the_pinned_async_source_and_operation() -> Result<(), String> {
    assert_eq!(digest(ASYNC_FIXTURE), ASYNC_FIXTURE_SHA256);
    let operation = async_operation();
    let request = async_request()?;
    assert!(is_pinned_async_timer_operation(&operation, &request)?);
    assert_wrong_async_source(&operation)?;
    assert_wrong_async_request(&operation)?;
    assert_wrong_async_operation(&request)?;
    Ok(())
}

fn assert_wrong_async_source(operation: &CatalogOperation) -> Result<(), String> {
    let mut wrong_source = async_request()?;
    wrong_source.source_sha256 = "different-source".to_owned();
    assert!(!is_pinned_async_timer_operation(operation, &wrong_source)?);
    Ok(())
}

fn assert_wrong_async_request(operation: &CatalogOperation) -> Result<(), String> {
    let mut wrong_request = async_request()?;
    wrong_request.case_id = "resources".to_owned();
    assert!(!is_pinned_async_timer_operation(operation, &wrong_request)?);

    let mut wrong_fixture = async_request()?;
    wrong_fixture.input = PathBuf::from(env!("CARGO_MANIFEST_DIR"))
        .join("tests/fixtures/html/aspects/script-resources.html")
        .canonicalize()
        .map_err(|error| error.to_string())?;
    assert!(!is_pinned_async_timer_operation(operation, &wrong_fixture)?);
    Ok(())
}

fn assert_wrong_async_operation(request: &FeatureRequest) -> Result<(), String> {
    let mut wrong_operation = async_operation();
    wrong_operation.operation_kind = "script-load-observe".to_owned();
    assert!(!is_pinned_async_timer_operation(&wrong_operation, request)?);
    Ok(())
}
