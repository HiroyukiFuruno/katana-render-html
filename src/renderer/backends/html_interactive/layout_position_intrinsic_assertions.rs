use super::super::super::HtmlInteractiveSession;
use super::super::super::tests::support::element_box;
use super::{RGBA_CHANNEL_COUNT, TARGET_BACKGROUND, VIEWPORT_HEIGHT, VIEWPORT_WIDTH};
use crate::renderer::backends::html_browser::{
    HtmlBrowserInput, HtmlBrowserSource, HtmlBrowserViewport,
};
use crate::renderer::backends::html_interactive::types::ElementBox;

pub(super) fn assert_target_after_scroll(
    session: &mut HtmlInteractiveSession,
    target: &ElementBox,
) -> Result<(), String> {
    session
        .dispatch_input(HtmlBrowserInput::Scroll {
            delta_x: 0.0,
            delta_y: 100.0,
        })
        .map_err(|error| error.to_string())?;
    assert_target_pixel(
        session,
        target.x + 1.0,
        target.y - 100.0 + target.height - 2.0,
    )
}

pub(super) fn start(html: &str) -> Result<HtmlInteractiveSession, String> {
    let source = HtmlBrowserSource::new(html, "https://example.test/positioned.html")
        .map_err(|error| error.to_string())?;
    let viewport = HtmlBrowserViewport::new(VIEWPORT_WIDTH, VIEWPORT_HEIGHT, 1.0)
        .map_err(|error| error.to_string())?;
    HtmlInteractiveSession::start(source, viewport).map_err(|error| error.to_string())
}

pub(super) fn target_box(session: &mut HtmlInteractiveSession) -> Result<ElementBox, String> {
    element_box(session, "target")
}

pub(super) fn assert_element_geometry(
    session: &mut HtmlInteractiveSession,
    id: &str,
    expected: (f32, f32, f32, f32),
) -> Result<(), String> {
    let element = element_box(session, id)?;
    assert_close(element.x, expected.0, &format!("{id} x"));
    assert_close(element.y, expected.1, &format!("{id} y"));
    assert_close(element.width, expected.2, &format!("{id} width"));
    assert_close(element.height, expected.3, &format!("{id} height"));
    Ok(())
}

pub(super) fn assert_target_pixel(
    session: &HtmlInteractiveSession,
    x: f32,
    y: f32,
) -> Result<(), String> {
    assert_pixel_color(session, x, y, TARGET_BACKGROUND)
}

pub(super) fn assert_pixel_color(
    session: &HtmlInteractiveSession,
    x: f32,
    y: f32,
    expected: [u8; RGBA_CHANNEL_COUNT],
) -> Result<(), String> {
    let frame = session.latest_frame().ok_or("missing target frame")?;
    let index = (y as usize * frame.viewport.width as usize + x as usize) * TARGET_BACKGROUND.len();
    let pixel = frame
        .pixels
        .get(index..index + TARGET_BACKGROUND.len())
        .ok_or("target pixel is outside frame")?;
    if pixel == expected {
        Ok(())
    } else {
        Err(format!("target pixel {pixel:?} != {expected:?}"))
    }
}

pub(super) fn assert_close(actual: f32, expected: f32, name: &str) {
    assert!(
        (actual - expected).abs() < 0.01,
        "{name}: expected {expected}, got {actual}"
    );
}
