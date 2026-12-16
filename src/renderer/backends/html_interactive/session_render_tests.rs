use super::super::tests::test_error;
use super::HtmlInteractiveSession;
use crate::renderer::backends::html_browser::{HtmlBrowserSource, HtmlBrowserViewport};

#[test]
fn opening_a_fragment_propagates_a_failure_during_the_first_layout() -> Result<(), String> {
    let html = r#"<div id="target">observer target</div><script>
        new IntersectionObserver(() => {
            throw new Error("first layout observer failed");
        }).observe(document.getElementById("target"));
        </script>"#;
    let source = HtmlBrowserSource::new(html, "https://example.test/initial.html#target")
        .map_err(test_error)?;
    let viewport = HtmlBrowserViewport::new(320, 200, 1.0).map_err(test_error)?;
    let error = HtmlInteractiveSession::start(source, viewport)
        .err()
        .ok_or("expected the first layout to fail")?;
    assert!(error.to_string().contains("first layout observer failed"));
    Ok(())
}

#[test]
fn stale_frame_identity_falls_back_to_a_new_frame() -> Result<(), String> {
    let mut session = solid_background_session()?;
    let mut frame = session.take_frame().ok_or("initial frame missing")?;
    frame.generation += 1;

    assert!(
        !session
            .refresh_preserving_frame(&mut frame)
            .map_err(test_error)?
    );
    assert_eq!(session.take_frame().map(|frame| frame.generation), Some(2));
    Ok(())
}

#[test]
fn refresh_with_unusable_rgba_backing_publishes_a_replacement() -> Result<(), String> {
    let mut session = solid_background_session()?;
    let mut frame = session.take_frame().ok_or("initial frame missing")?;
    let pixel_bytes = frame.pixels.len();
    frame.pixels.clear();

    assert!(
        !session
            .refresh_preserving_frame(&mut frame)
            .map_err(test_error)?
    );
    let replacement = session.take_frame().ok_or("replacement frame missing")?;
    assert_eq!(replacement.pixels.len(), pixel_bytes);
    assert_eq!(replacement.generation, 2);
    Ok(())
}

#[test]
fn refresh_raster_error_preserves_the_last_frame_backing() -> Result<(), String> {
    let source = HtmlBrowserSource::new(
        r##"<svg width="32" height="32"><rect id="shape" width="32" height="32" fill="#246"/></svg>
        <script>window.initialized = true;</script>"##,
        "https://example.test/refresh.html",
    )
    .map_err(test_error)?;
    let viewport = HtmlBrowserViewport::new(320, 200, 1.0).map_err(test_error)?;
    let mut session = HtmlInteractiveSession::start(source, viewport).map_err(test_error)?;
    let mut frame = session.take_frame().ok_or("initial frame missing")?;
    let backing = frame.pixels.as_ptr();
    let original = frame.pixels.clone();

    // DOM更新後、SVGのパースに失敗するまで元の描画領域を保持する。
    session.runtime.observe_feature_state(
        r#"(document.getElementById('shape').setAttribute('data-invalid', '\u0001'), true)"#,
    )?;
    let error = session
        .refresh_preserving_frame(&mut frame)
        .expect_err("expected invalid embedded SVG to fail");
    assert!(error.to_string().contains("parse"), "{error}");
    assert_eq!(frame.generation, 1);
    assert_eq!(frame.pixels.as_ptr(), backing);
    assert_eq!(frame.pixels, original);
    assert!(session.take_frame().is_none());
    Ok(())
}

fn solid_background_session() -> Result<HtmlInteractiveSession, String> {
    let source = HtmlBrowserSource::new(
        "<div style='width:120px;height:80px;background:#246'></div>",
        "https://example.test/refresh.html",
    )
    .map_err(test_error)?;
    let viewport = HtmlBrowserViewport::new(320, 200, 1.0).map_err(test_error)?;
    HtmlInteractiveSession::start(source, viewport).map_err(test_error)
}
