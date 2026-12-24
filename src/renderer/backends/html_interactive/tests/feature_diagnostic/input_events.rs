use super::super::super::HtmlInteractiveSession;
use super::super::support::{TestResult, to_string};
use super::contract::{CatalogOperation, FeatureRequest, OperationTrace};
use super::evidence::mark_operation_unknown;
use super::pointer::{operation_target, pointer_click_with_trace};
use serde_json::json;

pub(super) fn apply_filled_save(
    session: &mut HtmlInteractiveSession,
) -> TestResult<Vec<serde_json::Value>> {
    let mut steps = Vec::new();
    let input_id = operation_target(session, "#name")?.0;
    steps.extend(pointer_click_with_trace(session, input_id)?);
    let value_before = observe_input_value(session)?;
    session
        .dispatch_input(
            crate::renderer::backends::html_browser::HtmlBrowserInput::Text {
                text: "架空の名称".into(),
            },
        )
        .map_err(to_string)?;
    let value_after = observe_input_value(session)?;
    steps.push(json!({"kind":"text","targetNodeId":input_id,"text":"架空の名称","before":value_before,"after":value_after}));
    let save_id = operation_target(session, "#save")?.0;
    steps.extend(pointer_click_with_trace(session, save_id)?);
    Ok(steps)
}

fn observe_input_value(session: &mut HtmlInteractiveSession) -> TestResult<serde_json::Value> {
    session
        .runtime
        .observe_feature_state("document.querySelector('#name').value")
        .map_err(to_string)
}

pub(super) fn apply_tab_observation(
    session: &mut HtmlInteractiveSession,
    target_id: u64,
    trace: &mut OperationTrace,
) -> TestResult {
    let focused_before = session.focused_node;
    let active_before = observe_active_element_id(session)?;
    let focus_visible_before = session.focus_visible;
    session
        .dispatch_input(
            crate::renderer::backends::html_browser::HtmlBrowserInput::KeyDown {
                key: "Tab".into(),
            },
        )
        .map_err(to_string)?;
    let focused_after = session.focused_node;
    let active_after = observe_active_element_id(session)?;
    let target_focused = focused_after == Some(target_id);
    let active_target_matches = active_after.as_str() == Some("name");
    let focus_visible_after = session.focus_visible;
    let focus_visible = focus_visible_after && focused_after.is_some();
    trace.steps.push(json!({"kind":"key","key":"Tab","targetNodeId":target_id,"focusedNodeBefore":focused_before,"focusedNodeAfter":focused_after,"activeElementBefore":active_before,"activeElementAfter":active_after,"focusVisibleBefore":focus_visible_before,"focusVisibleAfter":focus_visible_after,"targetFocused":target_focused,"activeElementMatchesTarget":active_target_matches,"focusVisible":focus_visible}));
    if !target_focused || !active_target_matches || !focus_visible {
        mark_operation_unknown(
            trace,
            "Tab did not focus #name with matching activeElement and focus-visible state",
        );
    }
    Ok(())
}

fn observe_active_element_id(
    session: &mut HtmlInteractiveSession,
) -> TestResult<serde_json::Value> {
    session
        .runtime
        .observe_feature_state("document.activeElement.id")
        .map_err(to_string)
}

pub(super) fn apply_all_toc_links(
    session: &mut HtmlInteractiveSession,
    operation: &CatalogOperation,
    request: &FeatureRequest,
    trace: &mut OperationTrace,
) -> TestResult {
    let links = super::super::toc_diagnostic::capture_catalog_all_toc_links(
        session,
        &request.output.with_extension("toc"),
        request.width,
        request.height,
        operation.viewport.scale,
    )?;
    for link in &links {
        if let Some(pointer) = link
            .get("pointerTrace")
            .and_then(serde_json::Value::as_array)
        {
            trace.steps.extend(pointer.iter().cloned());
        }
    }
    trace.extra.insert("links".into(), json!(links));
    Ok(())
}
