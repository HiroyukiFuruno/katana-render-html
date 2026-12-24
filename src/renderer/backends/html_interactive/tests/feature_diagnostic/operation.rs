use super::super::support::TestResult;
use super::contract::{CatalogOperation, FeatureRequest};

pub(super) fn validate_operation_request(
    operation: &CatalogOperation,
    request: &FeatureRequest,
) -> TestResult {
    validate_operation_identity(operation, request)?;
    validate_operation_inventory(operation)
}

fn validate_operation_identity(
    operation: &CatalogOperation,
    request: &FeatureRequest,
) -> TestResult {
    if operation.schema != "krr-html84-operation-v1" {
        return Err("unsupported catalog operation schema".into());
    }
    let viewport = &operation.viewport;
    if viewport.width != request.width || viewport.height != request.height || viewport.scale != 1.0
    {
        return Err("catalog operation viewport differs from feature environment".into());
    }
    let expected_condition = format!(
        "{}/{}/{}x{}@{}",
        operation.case_id,
        operation.boundary_state,
        viewport.width,
        viewport.height,
        viewport.scale
    );
    if operation.condition_id != expected_condition {
        return Err(
            "catalog condition identity does not match its case, state, and viewport".into(),
        );
    }
    if operation.case_id != request.case_id {
        return Err("catalog operation case differs from legacy case environment".into());
    }
    Ok(())
}

pub(super) fn validate_operation_inventory(operation: &CatalogOperation) -> TestResult {
    let viewport = &operation.viewport;
    let expected_selector = catalog_target(&operation.case_id, &operation.boundary_state);
    if operation.target_selector.as_deref() != expected_selector {
        return Err("catalog operation target differs from the finite catalog".into());
    }
    let expected_kind = catalog_operation_kind(&operation.case_id, &operation.boundary_state)
        .ok_or_else(|| "unknown catalog case or boundary state".to_owned())?;
    if operation.operation_kind != expected_kind {
        return Err("unsupported or mismatched catalog operation".into());
    }
    if ![(1280, 900), (960, 720), (620, 900)].contains(&(viewport.width, viewport.height)) {
        return Err("catalog viewport is outside the finite inventory".into());
    }
    Ok(())
}

pub(super) fn catalog_target(case_id: &str, state: &str) -> Option<&'static str> {
    match (case_id, state) {
        ("typography", "ja-en-mixed" | "fractional-metrics") => Some(".mixed"),
        ("typography", "nowrap") => Some(".nowrap"),
        ("typography", "long-line") => Some("#long-line"),
        ("layout", "narrow-viewport") => Some(".flex"),
        ("layout", "multi-column") => Some(".grid"),
        ("layout", "min-content") => Some("#min-content"),
        ("table", "long-status") => Some(".badge"),
        ("table", "collapsed-border") => Some("table"),
        ("table", "rich-cell") => Some("tbody"),
        ("navigation", "top") => Some("#toc-a"),
        ("navigation", "middle") => Some("#toc-b"),
        ("navigation", "bottom") => Some("#toc-c"),
        ("navigation", "all-toc-links") => Some(".sidebar .toc-item[href^='#']"),
        ("input-state", "empty") => Some("#name"),
        ("input-state", "filled") => Some("#name"),
        ("input-state", "selected") => Some("#tab-advanced"),
        ("input-state", "expanded") => Some("#accordion"),
        ("input-state", "disabled") => Some("#disabled"),
        ("input-state", "focus-visible") => Some("#name"),
        ("decoration", "stacked") => Some(".alert"),
        ("decoration", "clipped" | "translucent") => Some(".overlay"),
        ("dynamic-dom" | "events" | "async" | "observers" | "resources", "expected-state") => None,
        _ => None,
    }
}

fn catalog_operation_kind(case_id: &str, state: &str) -> Option<&'static str> {
    Some(match (case_id, state) {
        ("navigation", "top" | "middle" | "bottom") => "navigation-pointer-click",
        ("navigation", "all-toc-links") => "navigation-all-pointer-clicks",
        ("input-state", "empty") => "input-state-empty",
        ("input-state", "filled") => "input-state-filled-save",
        ("input-state", "selected") => "input-state-selected",
        ("input-state", "expanded") => "input-state-expanded",
        ("input-state", "disabled") => "input-state-disabled-observe",
        ("input-state", "focus-visible") => "input-state-focus-visible-tab",
        ("dynamic-dom", "expected-state") => "script-load-observe",
        ("events", "expected-state") => "script-real-events",
        ("async", "expected-state") => "script-await-timer-microtask",
        ("observers", "expected-state") => "script-await-mutation-delivery",
        ("resources", "expected-state") => "script-await-resource-font",
        ("typography" | "layout" | "table" | "decoration", _)
            if catalog_target(case_id, state).is_some() =>
        {
            "load-and-observe-target"
        }
        _ => return None,
    })
}

pub(super) fn script_observation_target(case_id: &str) -> Option<&'static str> {
    match case_id {
        "dynamic-dom" => Some("#root p"),
        "events" => Some("#field"),
        "async" | "observers" | "resources" => Some("#state"),
        _ => None,
    }
}
