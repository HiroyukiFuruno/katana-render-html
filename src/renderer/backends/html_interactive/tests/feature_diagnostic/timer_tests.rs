use super::super::super::HtmlInteractiveSession;
use super::super::support::{TestResult, click_element, to_string};
use crate::renderer::backends::html_browser::{HtmlBrowserSource, HtmlBrowserViewport};

#[test]
fn delayed_timer_requires_host_time_advance() -> TestResult {
    let source = HtmlBrowserSource::new(
        "<output id=state>waiting</output><script>setTimeout(() => document.querySelector('#state').textContent = 'done', 25)</script>",
        "https://example.test/timer.html",
    )
    .map_err(to_string)?;
    let viewport = HtmlBrowserViewport::new(320, 240, 1.0).map_err(to_string)?;
    let mut session = HtmlInteractiveSession::start(source, viewport).map_err(to_string)?;
    assert_state(&mut session, "waiting")?;
    session.advance_time(24.0).map_err(to_string)?;
    assert_state(&mut session, "waiting")?;
    session.advance_time(1.0).map_err(to_string)?;
    assert_state(&mut session, "done")?;
    Ok(())
}

#[test]
fn timed_out_event_rejects_later_timer_advance() -> TestResult {
    let source = HtmlBrowserSource::new(
        "<button id=run style='margin:0' onclick=\"for (;;) {}\">Run</button>",
        "https://example.test/timeout.html",
    )
    .map_err(to_string)?;
    let viewport = HtmlBrowserViewport::new(320, 240, 1.0).map_err(to_string)?;
    let mut session = HtmlInteractiveSession::start(source, viewport).map_err(to_string)?;
    let timeout = click_element(&mut session, "run")
        .err()
        .ok_or("infinite event handler must time out")?;
    assert!(
        timeout.contains("timed out"),
        "unexpected timeout error: {timeout}"
    );
    let discarded = session
        .advance_time(1.0)
        .err()
        .ok_or("discarded runtime must reject timer advancement")?;
    assert!(
        discarded.to_string().contains("discarded"),
        "unexpected discarded runtime error: {discarded}"
    );
    Ok(())
}

fn assert_state(session: &mut HtmlInteractiveSession, expected: &str) -> TestResult {
    let actual = session
        .runtime
        .observe_feature_state("document.querySelector('#state')?.textContent")
        .map_err(to_string)?;
    assert_eq!(actual, expected);
    Ok(())
}
