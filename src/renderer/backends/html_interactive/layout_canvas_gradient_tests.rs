use crate::{HtmlBrowserInput, HtmlBrowserSession, HtmlBrowserSource, HtmlBrowserViewport};

const VIEWPORT_WIDTH: u32 = 32;
const VIEWPORT_HEIGHT: u32 = 900;
const DOCUMENT_HEIGHT: f32 = 1800.0;
const CHANNEL_COUNT: usize = 4;

#[test]
fn root_canvas_gradient_uses_the_layout_box_across_scroll_positions() -> Result<(), String> {
    for owner in ["body", "html"] {
        let mut session = start_session(owner, "linear-gradient(red, blue)")?;
        assert_eq!(frame(&session)?.content_height, DOCUMENT_HEIGHT);

        assert_gradient_endpoints(frame(&session)?, false)?;
        session
            .dispatch_input(HtmlBrowserInput::Scroll {
                delta_x: 0.0,
                delta_y: DOCUMENT_HEIGHT - VIEWPORT_HEIGHT as f32,
            })
            .map_err(|error| error.to_string())?;
        assert_gradient_endpoints(frame(&session)?, true)?;
    }
    Ok(())
}

#[test]
fn root_canvas_solid_background_remains_unchanged() -> Result<(), String> {
    for owner in ["body", "html"] {
        let mut session = start_session(owner, "#123456")?;
        assert_eq!(pixel(frame(&session)?, 1, 1)?, [0x12, 0x34, 0x56, 0xff]);
        session
            .dispatch_input(HtmlBrowserInput::Scroll {
                delta_x: 0.0,
                delta_y: DOCUMENT_HEIGHT - VIEWPORT_HEIGHT as f32,
            })
            .map_err(|error| error.to_string())?;
        assert_eq!(pixel(frame(&session)?, 1, 1)?, [0x12, 0x34, 0x56, 0xff]);
    }
    Ok(())
}

#[test]
fn body_gradient_repeats_at_the_root_height() -> Result<(), String> {
    let mut session =
        open_canvas("html{height:1200px}body{height:1800px;background:linear-gradient(red,blue)}")?;
    assert_channel_near(pixel(frame(&session)?, 1, 450)?[0], 159, "initial center");
    session
        .dispatch_input(HtmlBrowserInput::Scroll {
            delta_x: 0.0,
            delta_y: 900.0,
        })
        .map_err(|error| error.to_string())?;
    assert_channel_near(pixel(frame(&session)?, 1, 450)?[0], 223, "second tile");
    Ok(())
}

#[test]
fn short_root_repeats_the_gradient_within_one_viewport() -> Result<(), String> {
    let session =
        open_canvas("html{height:300px;background:linear-gradient(red,blue)}body{height:1800px}")?;
    for top in [0, 300, 600] {
        assert_channel_near(pixel(frame(&session)?, 1, top)?[0], 255, "tile start");
        assert_channel_near(pixel(frame(&session)?, 1, top + 299)?[2], 255, "tile end");
    }
    Ok(())
}

#[test]
fn content_height_does_not_stretch_the_root_background() -> Result<(), String> {
    for css in [
        "body{height:300px;background:linear-gradient(red,blue)}",
        "html{min-height:300px;background:linear-gradient(red,blue)}body{height:200px}",
    ] {
        let session = open_canvas(css)?;
        let output = frame(&session)?;
        assert_eq!(output.content_height, VIEWPORT_HEIGHT as f32);
        assert_channel_near(pixel(output, 1, 299)?[2], 255, "tile end");
        assert_channel_near(pixel(output, 1, 300)?[0], 255, "restart");
    }
    let empty = open_canvas("html{height:0;background:linear-gradient(red,blue)}")?;
    assert_eq!(pixel(frame(&empty)?, 1, 450)?, [255; CHANNEL_COUNT]);
    Ok(())
}

#[test]
fn repeated_background_keeps_the_root_offset() -> Result<(), String> {
    let session = open_canvas(
        "html{height:300px;margin-top:30px}body{height:1800px;background:linear-gradient(red,blue)}",
    )?;
    for start in [30, 330, 630] {
        assert_channel_near(pixel(frame(&session)?, 1, start - 1)?[2], 255, "tile end");
        assert_channel_near(pixel(frame(&session)?, 1, start)?[0], 255, "tile start");
    }
    Ok(())
}

fn start_session(owner: &str, background: &str) -> Result<HtmlBrowserSession, String> {
    open_canvas(&format!(
        "{owner}{{height:{DOCUMENT_HEIGHT}px;background:{background}}}"
    ))
}

fn open_canvas(css: &str) -> Result<HtmlBrowserSession, String> {
    let html = format!(
        "<!doctype html><html><head><style>html,body{{margin:0}}{css}</style></head><body></body></html>"
    );
    let source = HtmlBrowserSource::new(&html, "https://example.test/canvas-gradient.html")
        .map_err(|error| error.to_string())?;
    let viewport = HtmlBrowserViewport::new(VIEWPORT_WIDTH, VIEWPORT_HEIGHT, 1.0)
        .map_err(|error| error.to_string())?;
    HtmlBrowserSession::new(source, viewport).map_err(|error| error.to_string())
}

fn frame(session: &HtmlBrowserSession) -> Result<&crate::HtmlBrowserFrame, String> {
    session
        .latest_frame()
        .ok_or_else(|| "missing canvas frame".to_owned())
}

fn pixel(frame: &crate::HtmlBrowserFrame, x: u32, y: u32) -> Result<[u8; CHANNEL_COUNT], String> {
    let index = (y as usize * frame.viewport.width as usize + x as usize) * CHANNEL_COUNT;
    frame
        .pixels
        .get(index..index + CHANNEL_COUNT)
        .and_then(|value| value.try_into().ok())
        .ok_or_else(|| format!("missing pixel ({x}, {y})"))
}

fn assert_gradient_endpoints(
    frame: &crate::HtmlBrowserFrame,
    scrolled: bool,
) -> Result<(), String> {
    let top = pixel(frame, 1, 0)?;
    let bottom = pixel(frame, 1, VIEWPORT_HEIGHT - 1)?;
    if !scrolled {
        assert_channel_near(top[0], 255, "initial top red");
        assert_channel_near(top[2], 0, "initial top blue");
        assert_channel_near(bottom[0], 128, "initial bottom red");
        assert_channel_near(bottom[2], 128, "initial bottom blue");
    } else {
        assert_channel_near(top[0], 128, "scrolled top red");
        assert_channel_near(top[2], 128, "scrolled top blue");
        assert_channel_near(bottom[0], 0, "scrolled bottom red");
        assert_channel_near(bottom[2], 255, "scrolled bottom blue");
    }
    assert_eq!(top[3], 255);
    assert_eq!(bottom[3], 255);
    Ok(())
}

fn assert_channel_near(actual: u8, expected: u8, label: &str) {
    assert!(actual.abs_diff(expected) <= 2, "{label}: {actual}");
}
