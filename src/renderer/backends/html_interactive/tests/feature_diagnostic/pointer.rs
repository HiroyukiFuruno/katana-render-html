use super::super::super::HtmlInteractiveSession;
use super::super::support::{TestResult, to_string};
use serde_json::json;

pub(super) fn frame_metadata(session: &HtmlInteractiveSession) -> TestResult<serde_json::Value> {
    let frame = session.latest_frame().ok_or("missing actual html frame")?;
    Ok(
        json!({ "generation": frame.generation, "contentHeight": frame.content_height, "scrollY": frame.scroll_y }),
    )
}

pub(super) fn operation_target(
    session: &mut HtmlInteractiveSession,
    selector: &str,
) -> TestResult<(u64, bool)> {
    let node = session
        .runtime
        .query_feature_node(selector)
        .ok_or_else(|| format!("catalog target not found: {selector}"))?;
    let bounds = session
        .element_boxes
        .iter()
        .find(|item| item.node_id == node.0)
        .ok_or_else(|| format!("catalog target has no actual layout box: {selector}"))?;
    let frame = session.latest_frame().ok_or("missing actual html frame")?;
    let visible = bounds.width > 0.0
        && bounds.height > 0.0
        && bounds.x < frame.viewport.logical_width()
        && bounds.x + bounds.width > 0.0
        && bounds.y < frame.scroll_y + frame.viewport.logical_height()
        && bounds.y + bounds.height > frame.scroll_y;
    Ok((node.0, visible))
}

pub(super) fn pointer_click_with_trace(
    session: &mut HtmlInteractiveSession,
    node_id: u64,
) -> TestResult<Vec<serde_json::Value>> {
    let target = session
        .hit_targets
        .iter()
        .find(|target| target.node_id == node_id)
        .cloned()
        .ok_or("catalog target has no actual pointer hit target")?;
    let x = (target.x + target.width / 2.0).max(1.0);
    let y = (target.y + target.height / 2.0 - session.scroll_geometry.scroll_y).max(1.0);
    let trace = pointer_inputs(x, y);
    dispatch_pointer_trace(session, node_id, x, y, trace)
}

fn pointer_inputs(
    x: f32,
    y: f32,
) -> [(
    &'static str,
    crate::renderer::backends::html_browser::HtmlBrowserInput,
); 3] {
    use crate::renderer::backends::html_browser::HtmlBrowserInput;
    [
        ("move", HtmlBrowserInput::PointerMove { x, y }),
        ("down", HtmlBrowserInput::PointerDown { x, y, button: 0 }),
        ("up", HtmlBrowserInput::PointerUp { x, y, button: 0 }),
    ]
}

fn dispatch_pointer_trace(
    session: &mut HtmlInteractiveSession,
    node_id: u64,
    x: f32,
    y: f32,
    trace: [(
        &'static str,
        crate::renderer::backends::html_browser::HtmlBrowserInput,
    ); 3],
) -> TestResult<Vec<serde_json::Value>> {
    let mut steps = Vec::new();
    for (kind, input) in trace {
        let before = frame_metadata(session)?;
        session.dispatch_input(input).map_err(to_string)?;
        let after = frame_metadata(session)?;
        steps.push(json!({"kind": kind, "targetNodeId": node_id, "x": x, "y": y, "preFrame": before, "postFrame": after}));
    }
    Ok(steps)
}
