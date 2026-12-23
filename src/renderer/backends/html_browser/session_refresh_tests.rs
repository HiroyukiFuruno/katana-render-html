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
    let mut frame = session
        .latest_frame
        .take()
        .ok_or("frame missing before refresh")?;
    // 同期時のコピーとは区別して、描画側が直接バッファを再利用することを確認する。
    assert!(
        interactive
            .refresh_preserving_frame(&mut frame)
            .map_err(|error| error.to_string())?
    );
    session.latest_frame = Some(frame);
    let frame = session.latest_frame().ok_or("refreshed frame missing")?;
    let generation = frame.generation;
    let backing = frame.pixels.as_ptr();
    let _ = session.take_frame_update();

    session.refresh_frame().map_err(|error| error.to_string())?;

    let frame = session.take_frame_update().ok_or("frame update missing")?;
    assert!(frame.generation > generation);
    assert_eq!(frame.pixels.as_ptr(), backing);
    let generation = frame.generation;
    let navigation = session
        .take_navigation()
        .ok_or("navigation missing after refresh")?;
    assert_eq!(
        navigation.url.as_str(),
        "https://example.test/docs/linked.html"
    );
    session.refresh_frame().map_err(|error| error.to_string())?;
    let frame = session.take_frame_update().ok_or("frame update missing")?;
    assert!(frame.generation > generation);
    assert_eq!(frame.pixels.as_ptr(), backing);
    assert!(session.take_navigation().is_none());
    Ok(())
}

#[test]
fn refresh_replaces_a_stale_public_generation_and_publishes_it_once() -> Result<(), String> {
    let mut session = start_session()?;
    let _ = session.take_frame_update();
    let frame = session.latest_frame().ok_or("initial frame missing")?;
    let expected = frame.generation + 2;
    let original = frame.pixels.clone();
    // 内部の更新が先に完了した状態で、公開フレームの同期を要求する。
    session
        .interactive
        .as_mut()
        .ok_or("interactive session missing")?
        .refresh_frame()
        .map_err(|error| error.to_string())?;

    session.refresh_frame().map_err(|error| error.to_string())?;

    let replacement = session.take_frame_update().ok_or("replacement missing")?;
    assert_eq!(replacement.generation, expected);
    assert!(replacement.pixels == original);
    assert_eq!(
        session.latest_scroll_metrics().map(|m| m.generation),
        Some(expected)
    );
    assert!(session.take_frame_update().is_none());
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
        r##"<a href="linked.html" style="display:block;width:80px;height:40px;background:#246"></a>
        <svg xmlns="http://www.w3.org/2000/svg" width="120" height="40">
          <defs><clipPath id="partial" clipPathUnits="objectBoundingBox">
            <rect width="0.5" height="1"/>
          </clipPath></defs>
          <g clip-path="url(#partial)"><rect width="120" height="40" fill="#246"/></g>
          <svg x="10" y="10" width="20" height="20" transform="translate(3 2) rotate(5 20 20)">
            <rect width="20" height="20" fill="#e0e0e0" style="mix-blend-mode:multiply"/>
          </svg>
        </svg>"##,
        "https://example.test/docs/index.html",
    )
    .map_err(|error| error.to_string())?;
    let viewport = HtmlBrowserViewport::new(160, 120, 1.0).map_err(|error| error.to_string())?;
    HtmlBrowserSession::new(source, viewport).map_err(|error| error.to_string())
}
