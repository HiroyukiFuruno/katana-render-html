use super::{HtmlBrowserInput, HtmlBrowserSession, HtmlBrowserSource, HtmlBrowserViewport};

#[test]
fn refresh_reuses_the_published_backing_and_forwards_pending_navigation() -> Result<(), String> {
    let mut session = start_session()?;
    let interactive = session
        .interactive
        .as_mut()
        .ok_or("interactive session missing")?;
    for input in [
        HtmlBrowserInput::PointerDown {
            x: 20.0,
            y: 20.0,
            button: 0,
        },
        HtmlBrowserInput::PointerUp {
            x: 20.0,
            y: 20.0,
            button: 0,
        },
    ] {
        interactive
            .dispatch_input(input)
            .map_err(|error| error.to_string())?;
    }
    if let Some(frame) = interactive.take_frame() {
        session.latest_frame = Some(frame);
    }
    let frame = session
        .latest_frame()
        .ok_or("frame missing before refresh")?;
    let generation = frame.generation;
    let backing = frame.pixels.as_ptr();
    let _ = session.take_frame_update();

    session.refresh_frame().map_err(|error| error.to_string())?;

    let frame = session.take_frame_update().ok_or("frame update missing")?;
    assert!(frame.generation > generation);
    assert_eq!(frame.pixels.as_ptr(), backing);
    let navigation = session
        .take_navigation()
        .ok_or("navigation missing after refresh")?;
    assert_eq!(
        navigation.url.as_str(),
        "https://example.test/docs/linked.html"
    );
    Ok(())
}

#[test]
fn refresh_repopulates_an_absent_public_frame() -> Result<(), String> {
    let mut session = start_session()?;
    session.latest_frame = None;
    session.latest_scroll_metrics = None;
    session.frame_update_pending = false;

    session.refresh_frame().map_err(|error| error.to_string())?;

    assert_eq!(
        session.take_frame_update().map(|frame| frame.generation),
        Some(2)
    );
    assert!(session.latest_scroll_metrics().is_some());
    Ok(())
}

fn start_session() -> Result<HtmlBrowserSession, String> {
    let source = HtmlBrowserSource::new(
        "<a href='linked.html' style='display:block;width:80px;height:40px;background:#246'></a>",
        "https://example.test/docs/index.html",
    )
    .map_err(|error| error.to_string())?;
    let viewport = HtmlBrowserViewport::new(160, 120, 1.0).map_err(|error| error.to_string())?;
    HtmlBrowserSession::new(source, viewport).map_err(|error| error.to_string())
}
