use super::super::super::HtmlInteractiveSession;
use super::super::support::{TestResult, to_string};
use super::case_actions::apply_case_operation;
use super::contract::OperationTrace;
use super::input_events::apply_tab_observation;

const ACTION_POINTER_VIEWPORTS: [(u32, u32); 3] = [(1280, 900), (960, 720), (620, 900)];
const ACTION_POINTER_FIXTURE: &str = include_str!(concat!(
    env!("CARGO_MANIFEST_DIR"),
    "/tests/fixtures/html/interaction-fidelity.html"
));

#[test]
fn tab_operation_is_observed_only_when_focus_and_active_element_match() -> TestResult {
    let (mut session, target_id) = tab_session("<input id=name><button id=next>Next</button>")?;
    let mut trace = OperationTrace::default();

    apply_tab_observation(&mut session, target_id, &mut trace)?;

    let step = trace.steps.first().ok_or("Tab observation step missing")?;
    assert_eq!(step["focusedNodeAfter"], target_id);
    assert_eq!(step["activeElementAfter"], "name");
    assert_eq!(step["targetFocused"], true);
    assert_eq!(step["activeElementMatchesTarget"], true);
    assert_eq!(step["focusVisible"], true);
    assert!(!trace.extra.contains_key("status"));

    let html = "<input id=name><script>document.addEventListener('keydown', event => event.preventDefault());</script>";
    let (mut session, target_id) = tab_session(html)?;
    let mut trace = OperationTrace::default();
    apply_tab_observation(&mut session, target_id, &mut trace)?;
    assert_eq!(
        trace.extra.get("status"),
        Some(&serde_json::json!("unknown"))
    );
    Ok(())
}

fn tab_session(html: &str) -> TestResult<(HtmlInteractiveSession, u64)> {
    let mut session = super::super::support::start_with_viewport(html, 320, 240)?;
    let target_id = session
        .runtime
        .node_for_element_id("name")
        .map(|node| node.0)
        .ok_or("#name target missing")?;
    Ok((session, target_id))
}

fn assert_action_state(
    session: &mut HtmlInteractiveSession,
    expanded: &str,
    result: &str,
) -> TestResult {
    let actual = session.runtime.observe_feature_state(
        "({expanded:document.querySelector('#action').getAttribute('aria-expanded'),result:document.querySelector('#result').textContent})",
    ).map_err(to_string)?;
    assert_eq!(
        actual,
        serde_json::json!({"expanded": expanded, "result": result})
    );
    Ok(())
}

#[test]
fn action_pointer_case_clicks_authored_fixture_at_all_performance_viewports() -> TestResult {
    for (width, height) in ACTION_POINTER_VIEWPORTS {
        let mut session =
            super::super::support::start_with_viewport(ACTION_POINTER_FIXTURE, width, height)?;
        assert_action_state(&mut session, "false", "")?;
        apply_case_operation(&mut session, "action-pointer")?;
        assert_action_state(&mut session, "true", "opened")?;
        apply_case_operation(&mut session, "action-pointer")?;
        assert_action_state(&mut session, "false", "closed")?;
    }
    Ok(())
}
