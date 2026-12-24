use super::super::super::HtmlInteractiveSession;
use super::super::support::{TestResult, to_string};
use super::contract::{CatalogOperation, FeatureRequest, OperationTrace};
use super::evidence::mark_operation_unknown;
use super::script_events::observe_event_state;
use serde_json::json;
use std::path::PathBuf;

pub(super) const ASYNC_FIXTURE_SHA256: &str =
    "25fe97f94919d77d994bc193ce5b7d94ffae8d9dedd84a160061725fd43d08c7";
const ASYNC_FIXTURE_INITIAL_STATE: &str = "initial";
pub(super) const ASYNC_FIXTURE_EXPECTED_STATE: &str = "microtask>ready>timer";

pub(super) fn apply_timer_observation(
    session: &mut HtmlInteractiveSession,
    operation: &CatalogOperation,
    request: &FeatureRequest,
    before: &serde_json::Value,
    trace: &mut OperationTrace,
) -> TestResult {
    let expected = expected_async_timer_state(session, operation, request)?;
    let timer_ran = session.runtime.advance_timers(0.0).map_err(to_string)?;
    if timer_ran {
        session.refresh_frame().map_err(to_string)?;
    }
    let after = observe_event_state(session, request)?;
    let verified = expected
        .as_ref()
        .is_some_and(|expected| async_timer_state_matches(timer_ran, before, &after, expected));
    if !verified {
        mark_operation_unknown(
            trace,
            "Timer delivery did not match the pinned async fixture state transition",
        );
    }
    record_timer_delivery(trace, timer_ran, before, after, verified);
    Ok(())
}

fn record_timer_delivery(
    trace: &mut OperationTrace,
    timer_ran: bool,
    before: &serde_json::Value,
    after: serde_json::Value,
    verified: bool,
) {
    let delivery = if timer_ran {
        "timer-and-microtask"
    } else {
        "session-load-settled"
    };
    trace.extra.insert("delivery".into(), json!(delivery));
    trace.steps.push(json!({"kind":"host-time-advance","elapsedMs":0.0,"timerRan":timer_ran,"microtaskCheckpoint":"runtime-advance-timers","stateBefore":before,"stateAfter":after,"fixtureStateVerified":verified}));
}

fn expected_async_timer_state(
    session: &mut HtmlInteractiveSession,
    operation: &CatalogOperation,
    request: &FeatureRequest,
) -> TestResult<Option<serde_json::Value>> {
    if !is_pinned_async_timer_operation(operation, request)? {
        return Ok(None);
    }
    let expected = session
        .runtime
        .observe_feature_state("JSON.parse(document.querySelector('#expected-state').textContent)")
        .map_err(to_string)?;
    Ok((expected == json!(ASYNC_FIXTURE_EXPECTED_STATE)).then_some(expected))
}

pub(super) fn is_pinned_async_timer_operation(
    operation: &CatalogOperation,
    request: &FeatureRequest,
) -> TestResult<bool> {
    let fixture = PathBuf::from(env!("CARGO_MANIFEST_DIR"))
        .join("tests/fixtures/html/aspects/script-async.html")
        .canonicalize()
        .map_err(to_string)?;
    Ok(operation.schema == "krr-html84-operation-v1"
        && operation.case_id == "async"
        && operation.boundary_state == "expected-state"
        && operation.operation_kind == "script-await-timer-microtask"
        && operation.target_selector.is_none()
        && [(1280, 900), (960, 720), (620, 900)]
            .contains(&(operation.viewport.width, operation.viewport.height))
        && operation.viewport.scale == 1.0
        && operation.condition_id
            == format!(
                "async/expected-state/{}x{}@{}",
                operation.viewport.width, operation.viewport.height, operation.viewport.scale
            )
        && request.case_id == "async"
        && request.input == fixture
        && request.source_sha256 == ASYNC_FIXTURE_SHA256)
}

pub(super) fn async_timer_state_matches(
    timer_ran: bool,
    before: &serde_json::Value,
    after: &serde_json::Value,
    expected: &serde_json::Value,
) -> bool {
    if timer_ran {
        before.as_str() == Some(ASYNC_FIXTURE_INITIAL_STATE) && after == expected
    } else {
        before == expected && after == expected
    }
}
