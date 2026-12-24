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

#[test]
fn event_click_follows_the_button_when_an_input_precedes_it() -> TestResult {
    let html = include_str!(concat!(
        env!("CARGO_MANIFEST_DIR"),
        "/tests/fixtures/html/aspects/script-events.html"
    ));
    for (width, height) in ACTION_POINTER_VIEWPORTS {
        let mut session = super::super::support::start_with_viewport(html, width, height)?;
        let field = session
            .runtime
            .query_feature_node("#field")
            .ok_or("missing input")?
            .0;
        let button = session
            .runtime
            .query_feature_node("button")
            .ok_or("missing button")?
            .0;
        super::pointer::pointer_click_with_trace(&mut session, field)?;
        // 旧測定での送信位置は、入力欄の幅を反映したレイアウトでは入力欄に当たる。
        let old = session
            .hit_target_at(37.329_987, 21.5)
            .ok_or("old point is outside the input")?;
        assert_eq!(old.node_id, field);
        let target = session
            .hit_targets
            .iter()
            .find(|hit| hit.node_id == button)
            .ok_or("missing submit hit target")?;
        let center = (
            target.x + target.width / 2.0,
            target.y + target.height / 2.0,
        );
        assert_eq!(
            session
                .hit_target_at(center.0, center.1)
                .map(|hit| hit.node_id),
            Some(button)
        );
        let steps = super::pointer::pointer_click_with_trace(&mut session, button)?;
        assert_eq!(steps.len(), 3);
        for step in steps {
            assert_eq!(step["targetNodeId"], button);
            assert_eq!(step["x"], center.0);
            assert_eq!(step["y"], center.1);
        }
        let result = session
            .runtime
            .observe_feature_state("document.querySelector('#result').textContent")
            .map_err(to_string)?;
        assert_eq!(result, "capture>bubble>capture>bubble>submit");
    }
    Ok(())
}

#[test]
fn pointer_click_rejects_a_button_hidden_by_an_overlapping_button() -> TestResult {
    let html = r#"<style>
        html,body { margin: 0 }
        #intended, #front { position: absolute; left: 20px; top: 20px; width: 120px; height: 40px }
        #intended { z-index: 1 }
        #front { z-index: 2 }
    </style><button id="intended">Intended</button><button id="front">Front</button>"#;
    let mut session = super::super::support::start_with_viewport(html, 320, 240)?;
    let intended = session
        .runtime
        .query_feature_node("#intended")
        .ok_or("missing intended button")?
        .0;
    let front = session
        .runtime
        .query_feature_node("#front")
        .ok_or("missing front button")?
        .0;
    let target = session
        .hit_targets
        .iter()
        .find(|target| target.node_id == intended)
        .ok_or("missing intended hit target")?;
    let center = (
        target.x + target.width / 2.0,
        target.y + target.height / 2.0,
    );

    assert_eq!(
        session
            .hit_target_at(center.0, center.1)
            .map(|hit| hit.node_id),
        Some(front)
    );
    assert!(super::pointer::pointer_click_with_trace(&mut session, intended).is_err());
    Ok(())
}
