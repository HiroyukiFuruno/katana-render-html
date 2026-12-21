use super::super::super::HtmlInteractiveSession;
use super::super::support::{TestResult, to_string};
use super::contract::{FeatureRequest, OperationTrace};
use super::pointer::pointer_click_with_trace;
use serde_json::json;

pub(super) fn apply_script_events(
    session: &mut HtmlInteractiveSession,
    request: &FeatureRequest,
    field_id: u64,
    trace: &mut OperationTrace,
) -> TestResult {
    let before_focus = observe_event_state(session, request)?;
    trace
        .steps
        .extend(pointer_click_with_trace(session, field_id)?);
    let focused = session.focused_input == Some(field_id);
    let after_focus = observe_event_state(session, request)?;
    let mut events = vec![
        json!({"type":"focus","targetNodeId":field_id,"focused":focused,"stateBefore":before_focus,"stateAfter":after_focus}),
    ];
    append_input_event(session, request, field_id, trace, &mut events)?;
    append_key_event(session, request, field_id, trace, &mut events)?;
    append_submit_events(session, request, trace, &mut events)?;
    trace.extra.insert("events".into(), json!(events));
    Ok(())
}

pub(super) fn observe_event_state(
    session: &mut HtmlInteractiveSession,
    request: &FeatureRequest,
) -> TestResult<serde_json::Value> {
    session
        .runtime
        .observe_feature_state(&request.expression)
        .map_err(to_string)
}

fn append_input_event(
    session: &mut HtmlInteractiveSession,
    request: &FeatureRequest,
    field_id: u64,
    trace: &mut OperationTrace,
    events: &mut Vec<serde_json::Value>,
) -> TestResult {
    let before = observe_event_state(session, request)?;
    session
        .dispatch_input(
            crate::renderer::backends::html_browser::HtmlBrowserInput::Text {
                text: "入力".into(),
            },
        )
        .map_err(to_string)?;
    let after = observe_event_state(session, request)?;
    trace.steps.push(json!({
        "kind":"text", "targetNodeId":field_id, "text":"入力",
        "stateBefore":before, "stateAfter":after
    }));
    events.push(
        json!({"type":"input","targetNodeId":field_id,"stateBefore":before,"stateAfter":after}),
    );
    Ok(())
}

fn append_key_event(
    session: &mut HtmlInteractiveSession,
    request: &FeatureRequest,
    field_id: u64,
    trace: &mut OperationTrace,
    events: &mut Vec<serde_json::Value>,
) -> TestResult {
    append_key_down_event(session, request, field_id, trace, events)?;
    append_key_up_event(session, request, field_id, trace, events)
}

fn append_key_down_event(
    session: &mut HtmlInteractiveSession,
    request: &FeatureRequest,
    field_id: u64,
    trace: &mut OperationTrace,
    events: &mut Vec<serde_json::Value>,
) -> TestResult {
    let before = observe_event_state(session, request)?;
    session
        .dispatch_input(
            crate::renderer::backends::html_browser::HtmlBrowserInput::KeyDown {
                key: "Shift".into(),
            },
        )
        .map_err(to_string)?;
    let after = observe_event_state(session, request)?;
    trace.steps.push(json!({
        "kind":"key_down", "targetNodeId":field_id, "key":"Shift",
        "stateBefore":before, "stateAfter":after
    }));
    events.push(json!({"type":"keydown","targetNodeId":field_id,"key":"Shift","stateBefore":before,"stateAfter":after}));
    Ok(())
}

fn append_key_up_event(
    session: &mut HtmlInteractiveSession,
    request: &FeatureRequest,
    field_id: u64,
    trace: &mut OperationTrace,
    events: &mut Vec<serde_json::Value>,
) -> TestResult {
    let before_key_up = observe_event_state(session, request)?;
    session
        .dispatch_input(
            crate::renderer::backends::html_browser::HtmlBrowserInput::KeyUp {
                key: "Shift".into(),
            },
        )
        .map_err(to_string)?;
    let after_key_up = observe_event_state(session, request)?;
    trace.steps.push(json!({
        "kind":"key_up", "targetNodeId":field_id, "key":"Shift",
        "stateBefore":before_key_up, "stateAfter":after_key_up
    }));
    events.push(json!({
        "type":"keyup", "targetNodeId":field_id, "key":"Shift",
        "stateBefore":before_key_up, "stateAfter":after_key_up
    }));
    Ok(())
}

fn append_submit_events(
    session: &mut HtmlInteractiveSession,
    request: &FeatureRequest,
    trace: &mut OperationTrace,
    events: &mut Vec<serde_json::Value>,
) -> TestResult {
    let button_id = session
        .runtime
        .query_feature_node("button")
        .ok_or("script event button target is missing")?
        .0;
    let form_id = session
        .runtime
        .query_feature_node("form")
        .ok_or("script event form target is missing")?
        .0;
    let before = observe_event_state(session, request)?;
    trace
        .steps
        .extend(pointer_click_with_trace(session, button_id)?);
    let after = observe_event_state(session, request)?;
    events.push(
        json!({"type":"click","targetNodeId":button_id,"stateBefore":before,"stateAfter":after}),
    );
    events.push(
        json!({"type":"submit","targetNodeId":form_id,"stateBefore":before,"stateAfter":after}),
    );
    Ok(())
}
