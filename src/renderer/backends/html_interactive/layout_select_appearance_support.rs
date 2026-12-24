use super::super::types::{ElementBox, HitTarget};
use super::{DEVICE_SCALE, HTML, HtmlInteractiveSession, RGBA_CHANNELS, test_error};
use crate::renderer::backends::html_browser::{HtmlBrowserSource, HtmlBrowserViewport};

const SELECT_APPEARANCE_VIEWPORT_WIDTH: u32 = 160;
const SELECT_APPEARANCE_VIEWPORT_HEIGHT: u32 = 277;
const TEXT_MEASUREMENT_TOLERANCE: f32 = 1.0 / 64.0;

pub(super) fn session() -> Result<HtmlInteractiveSession, String> {
    session_at_device_scale(HTML, DEVICE_SCALE)
}

pub(super) fn session_at_device_scale(
    html: &str,
    device_scale: f32,
) -> Result<HtmlInteractiveSession, String> {
    let source = HtmlBrowserSource::new(html, "https://example.test/select-appearance")
        .map_err(test_error)?;
    let viewport = HtmlBrowserViewport::new(
        (SELECT_APPEARANCE_VIEWPORT_WIDTH as f32 * device_scale) as u32,
        (SELECT_APPEARANCE_VIEWPORT_HEIGHT as f32 * device_scale) as u32,
        device_scale,
    )
    .map_err(test_error)?;
    HtmlInteractiveSession::start(source, viewport).map_err(test_error)
}

pub(super) fn box_for(
    session: &mut HtmlInteractiveSession,
    id: &str,
) -> Result<ElementBox, String> {
    let node_id = select_node_id(session, id)?;
    select_box(&session.element_boxes, node_id, id).cloned()
}

pub(super) fn select_node_id(
    session: &mut HtmlInteractiveSession,
    id: &str,
) -> Result<u64, String> {
    session
        .runtime
        .node_for_element_id(id)
        .map(|node| node.0)
        .ok_or_else(|| format!("missing select {id}"))
}

pub(super) fn select_box<'a>(
    boxes: &'a [ElementBox],
    node_id: u64,
    id: &str,
) -> Result<&'a ElementBox, String> {
    boxes
        .iter()
        .find(|element| element.node_id == node_id)
        .ok_or_else(|| format!("missing select box {id}"))
}

pub(super) fn assert_dimensions(
    session: &mut HtmlInteractiveSession,
    id: &str,
    width: f32,
    height: f32,
) -> Result<(), String> {
    let element = box_for(session, id)?;
    assert!(
        (element.width - width).abs() <= TEXT_MEASUREMENT_TOLERANCE,
        "{id} width: expected {width}, got {}",
        element.width
    );
    assert_eq!(element.height, height, "{id} height");
    Ok(())
}

pub(super) fn target_for<'a>(
    session: &'a mut HtmlInteractiveSession,
    id: &str,
) -> Option<&'a HitTarget> {
    let node_id = session.runtime.node_for_element_id(id)?.0;
    session
        .hit_targets
        .iter()
        .find(|target| target.node_id == node_id)
}

pub(super) fn assert_pixels(
    session: &HtmlInteractiveSession,
    x: f32,
    y: f32,
    samples: &[(u32, u32, [u8; RGBA_CHANNELS])],
) -> Result<(), String> {
    let frame = session.latest_frame().ok_or("missing select frame")?;
    for &(offset_x, offset_y, expected) in samples {
        let pixel_x = x as u32 + offset_x;
        let pixel_y = y as u32 + offset_y;
        let start =
            (pixel_y as usize * frame.viewport.width as usize + pixel_x as usize) * RGBA_CHANNELS;
        let actual = frame
            .pixels
            .get(start..start + RGBA_CHANNELS)
            .ok_or(format!("missing pixel ({pixel_x}, {pixel_y})"))?;
        assert_eq!(actual, expected, "pixel ({pixel_x}, {pixel_y})");
    }
    Ok(())
}
