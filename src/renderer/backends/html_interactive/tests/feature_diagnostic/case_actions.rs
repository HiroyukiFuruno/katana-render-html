use super::super::super::HtmlInteractiveSession;
use super::super::support::{TestResult, click_element, to_string};

pub(super) fn apply_case_operation(
    session: &mut HtmlInteractiveSession,
    case_id: &str,
) -> TestResult {
    if case_id == "action-pointer" {
        return click_element(session, "action");
    }
    if case_id == "events" {
        click_element(session, "field")?;
        return apply_events_operation(session);
    }
    let Some(operation) = case_id.strip_prefix("input-state:") else {
        return Ok(());
    };
    apply_input_state_operation(session, operation)
}

fn apply_input_state_operation(
    session: &mut HtmlInteractiveSession,
    operation: &str,
) -> TestResult {
    match operation {
        "empty" | "disabled" => Ok(()),
        "filled" => {
            click_element(session, "name")?;
            session
                .dispatch_input(
                    crate::renderer::backends::html_browser::HtmlBrowserInput::Text {
                        text: "架空の名称".to_owned(),
                    },
                )
                .map_err(to_string)?;
            click_element(session, "save")
        }
        "selected" => click_element(session, "tab-advanced"),
        "expanded" => click_element(session, "accordion"),
        "focus-visible" => session
            .dispatch_input(
                crate::renderer::backends::html_browser::HtmlBrowserInput::KeyDown {
                    key: "Tab".to_owned(),
                },
            )
            .map_err(to_string),
        _ => Err(format!("unknown input-state operation: {operation}")),
    }
}

fn apply_events_operation(session: &mut HtmlInteractiveSession) -> TestResult {
    session
        .dispatch_input(
            crate::renderer::backends::html_browser::HtmlBrowserInput::Text {
                text: "入力".to_owned(),
            },
        )
        .map_err(to_string)?;
    session
        .dispatch_input(
            crate::renderer::backends::html_browser::HtmlBrowserInput::KeyDown {
                key: "Shift".to_owned(),
            },
        )
        .map_err(to_string)?;
    session
        .dispatch_input(
            crate::renderer::backends::html_browser::HtmlBrowserInput::KeyUp {
                key: "Shift".to_owned(),
            },
        )
        .map_err(to_string)?;
    let target = submit_target(session)?;
    let x = target.x + 1.0;
    let y = target.y + 1.0 - session.scroll_geometry.scroll_y;
    dispatch_pointer_pair(session, x, y)
}

fn submit_target(
    session: &mut HtmlInteractiveSession,
) -> TestResult<super::super::super::types::HitTarget> {
    let button = session
        .runtime
        .query_feature_node("button")
        .ok_or("missing submit button node")?;
    session
        .hit_targets
        .iter()
        .find(|target| target.node_id == button.0)
        .cloned()
        .ok_or_else(|| "missing submit button target".to_string())
}

fn dispatch_pointer_pair(session: &mut HtmlInteractiveSession, x: f32, y: f32) -> TestResult {
    session
        .dispatch_input(
            crate::renderer::backends::html_browser::HtmlBrowserInput::PointerDown {
                x,
                y,
                button: 0,
            },
        )
        .map_err(to_string)?;
    session
        .dispatch_input(
            crate::renderer::backends::html_browser::HtmlBrowserInput::PointerUp {
                x,
                y,
                button: 0,
            },
        )
        .map_err(to_string)
}
