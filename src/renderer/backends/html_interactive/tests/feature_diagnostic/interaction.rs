use super::super::super::HtmlInteractiveSession;
use super::super::support::{TestResult, to_string};
use super::contract::{CatalogOperation, FeatureRequest, OperationStart, OperationTrace};
use super::evidence::{
    add_navigation_result, build_operation_evidence, current_location_hash,
    validate_source_unchanged,
};
use super::input_events::{apply_all_toc_links, apply_filled_save, apply_tab_observation};
use super::operation::script_observation_target;
use super::pointer::{frame_metadata, operation_target, pointer_click_with_trace};
use super::resources::{apply_mutation_observation, apply_resource_settled_observation};
use super::script_events::apply_script_events;
use super::timers::apply_timer_observation;

pub(super) fn apply_catalog_operation(
    session: &mut HtmlInteractiveSession,
    operation: &CatalogOperation,
    request: &FeatureRequest,
    before: serde_json::Value,
) -> TestResult<serde_json::Value> {
    let start = prepare_operation_start(session, operation)?;
    let trace = run_catalog_operation(session, operation, request, start.target_id, &before)?;
    finish_catalog_operation(session, operation, request, before, start, trace)
}

fn prepare_operation_start(
    session: &mut HtmlInteractiveSession,
    operation: &CatalogOperation,
) -> TestResult<OperationStart> {
    let selector = operation
        .target_selector
        .as_deref()
        .or_else(|| script_observation_target(&operation.case_id));
    let target = selector
        .map(|value| operation_target(session, value))
        .transpose()?;
    let (target_id, target_visible) = target.unwrap_or((0, false));
    Ok(OperationStart {
        selector: selector.map(str::to_owned),
        target_id,
        target_visible,
        pre_frame: frame_metadata(session)?,
        hash_before: current_location_hash(session),
    })
}

fn finish_catalog_operation(
    session: &mut HtmlInteractiveSession,
    operation: &CatalogOperation,
    request: &FeatureRequest,
    before: serde_json::Value,
    start: OperationStart,
    mut trace: OperationTrace,
) -> TestResult<serde_json::Value> {
    let after = session
        .runtime
        .observe_feature_state(&request.expression)
        .map_err(to_string)?;
    let post_frame = frame_metadata(session)?;
    add_navigation_result(session, operation, &start.hash_before, &mut trace.extra)?;
    validate_source_unchanged(request)?;
    build_operation_evidence(operation, request, start, before, after, post_frame, trace)
}

fn run_catalog_operation(
    session: &mut HtmlInteractiveSession,
    operation: &CatalogOperation,
    request: &FeatureRequest,
    target_id: u64,
    before: &serde_json::Value,
) -> TestResult<OperationTrace> {
    match operation.operation_kind.as_str() {
        "load-and-observe-target"
        | "input-state-empty"
        | "input-state-disabled-observe"
        | "script-load-observe" => Ok(OperationTrace::default()),
        "input-state-filled-save"
        | "input-state-selected"
        | "input-state-expanded"
        | "input-state-focus-visible-tab"
        | "navigation-pointer-click" => run_visual_operation(session, operation, target_id),
        "navigation-all-pointer-clicks" => run_all_toc_operation(session, operation, request),
        "script-real-events"
        | "script-await-timer-microtask"
        | "script-await-mutation-delivery"
        | "script-await-resource-font" => {
            run_script_operation(session, operation, request, target_id, before)
        }
        _ => Err(format!(
            "unknown catalog operation: {}",
            operation.operation_kind
        )),
    }
}

fn run_visual_operation(
    session: &mut HtmlInteractiveSession,
    operation: &CatalogOperation,
    target_id: u64,
) -> TestResult<OperationTrace> {
    let mut trace = OperationTrace::default();
    match operation.operation_kind.as_str() {
        "input-state-filled-save" => trace.steps = apply_filled_save(session)?,
        "input-state-selected" | "input-state-expanded" | "navigation-pointer-click" => {
            trace.steps = pointer_click_with_trace(session, target_id)?;
        }
        "input-state-focus-visible-tab" => apply_tab_observation(session, target_id, &mut trace)?,
        _ => return Err("unsupported visual catalog operation".into()),
    }
    Ok(trace)
}

fn run_all_toc_operation(
    session: &mut HtmlInteractiveSession,
    operation: &CatalogOperation,
    request: &FeatureRequest,
) -> TestResult<OperationTrace> {
    let mut trace = OperationTrace::default();
    apply_all_toc_links(session, operation, request, &mut trace)?;
    Ok(trace)
}

fn run_script_operation(
    session: &mut HtmlInteractiveSession,
    operation: &CatalogOperation,
    request: &FeatureRequest,
    target_id: u64,
    before: &serde_json::Value,
) -> TestResult<OperationTrace> {
    let mut trace = OperationTrace::default();
    match operation.operation_kind.as_str() {
        "script-real-events" => apply_script_events(session, request, target_id, &mut trace)?,
        "script-await-timer-microtask" => {
            apply_timer_observation(session, operation, request, before, &mut trace)?
        }
        "script-await-mutation-delivery" => {
            apply_mutation_observation(session, request, before, &mut trace)?
        }
        "script-await-resource-font" => {
            apply_resource_settled_observation(session, operation, request, before, &mut trace)?;
        }
        _ => return Err("unsupported script catalog operation".into()),
    }
    Ok(trace)
}
