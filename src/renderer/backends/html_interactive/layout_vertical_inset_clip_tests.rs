use super::tests::support::{element_box, start_with_viewport};
use crate::{HtmlBrowserSession, HtmlBrowserSource, HtmlBrowserViewport};

const VIEWPORT_WIDTH: u32 = 240;
const VIEWPORT_HEIGHT: u32 = 160;
const CHANNEL_COUNT: usize = 4;

#[test]
fn vertical_inset_clip_keeps_the_following_paragraph_visible() -> Result<(), String> {
    for mode in ["vertical-rl", "vertical-lr"] {
        let control = open_case(mode, false)?;
        let control_frame = frame(&control)?;
        let control_red = colored_pixels(control_frame, Color::Red);
        let control_blue = colored_pixels(control_frame, Color::Blue);
        assert!(
            !control_red.is_empty(),
            "control red text missing in {mode}"
        );
        assert!(
            !control_blue.is_empty(),
            "control blue text missing in {mode}"
        );

        let clipped = open_case(mode, true)?;
        let clipped_frame = frame(&clipped)?;
        assert!(colored_pixels(clipped_frame, Color::Red).is_empty());
        assert_eq!(colored_pixels(clipped_frame, Color::Blue), control_blue);
    }
    Ok(())
}

#[test]
fn inline_inset_clip_hides_red_span_without_moving_blue_text() -> Result<(), String> {
    for mode in ["vertical-rl", "vertical-lr", "horizontal-tb"] {
        let control = open_inline_case(mode, None, false)?;
        let control_frame = frame(&control)?;
        let control_blue = colored_pixels(control_frame, Color::Blue);
        assert!(!colored_pixels(control_frame, Color::Red).is_empty());
        assert!(!control_blue.is_empty());

        let clipped = open_inline_case(mode, Some("inset(50%)"), false)?;
        let clipped_frame = frame(&clipped)?;
        assert!(colored_pixels(clipped_frame, Color::Red).is_empty());
        assert_eq!(colored_pixels(clipped_frame, Color::Blue), control_blue);
    }
    Ok(())
}

#[test]
fn inline_inset_clip_nested_span_reduces_red_without_moving_blue_text() -> Result<(), String> {
    for mode in ["vertical-rl", "vertical-lr", "horizontal-tb"] {
        let control = open_inline_case(mode, None, true)?;
        let control_frame = frame(&control)?;
        let control_red = colored_pixels(control_frame, Color::Red);
        let control_blue = colored_pixels(control_frame, Color::Blue);
        assert!(!control_red.is_empty());
        assert!(!control_blue.is_empty());

        let clipped = open_inline_case(mode, Some("inset(0 50% 0 0)"), true)?;
        let clipped_frame = frame(&clipped)?;
        let clipped_red = colored_pixels(clipped_frame, Color::Red);
        assert!(!clipped_red.is_empty());
        assert!(clipped_red.len() < control_red.len());
        assert_eq!(colored_pixels(clipped_frame, Color::Blue), control_blue);
    }
    Ok(())
}

#[test]
fn inline_inset_clip_uses_the_bounds_of_the_nested_glyphs() -> Result<(), String> {
    for mode in ["vertical-rl", "vertical-lr", "horizontal-tb"] {
        let html = document(
            mode,
            "<span id='outer' style='clip-path:inset(0 50% 0 0)'><span id='inner'>隠</span></span>",
        );
        let mut session = start_with_viewport(&html, VIEWPORT_WIDTH, VIEWPORT_HEIGHT)?;
        let outer = element_box(&mut session, "outer")?;
        let inner = element_box(&mut session, "inner")?;
        assert_eq!(
            (outer.x, outer.y, outer.width, outer.height),
            (inner.x, inner.y, inner.width, inner.height),
            "{mode}"
        );
    }
    Ok(())
}

fn open_case(mode: &str, clipped: bool) -> Result<HtmlBrowserSession, String> {
    let clip = if clipped { ";clip-path:inset(50%)" } else { "" };
    let content = format!(
        "<p style='margin:0{clip}'><span style='color:red'>隠</span></p><p style='margin:0'><span style='color:blue'>本文</span></p>"
    );
    open_frame(mode, &content)
}

fn open_inline_case(
    mode: &str,
    clip: Option<&str>,
    nested: bool,
) -> Result<HtmlBrowserSession, String> {
    let clip = clip.map_or_else(String::new, |value| format!(";clip-path:{value}"));
    let text = if nested { "<span>隠</span>" } else { "隠" };
    let content =
        format!("<span style='color:red{clip}'>{text}</span><span style='color:blue'>本文</span>");
    open_frame(mode, &content)
}

fn document(mode: &str, content: &str) -> String {
    format!(
        "<!doctype html><html><head><style>html,body{{margin:0}}</style></head><body><div style='writing-mode:{mode};text-orientation:upright;width:160px;height:120px;font-size:20px;line-height:20px'>{content}</div></body></html>"
    )
}

fn open_frame(mode: &str, content: &str) -> Result<HtmlBrowserSession, String> {
    let html = document(mode, content);
    let source = HtmlBrowserSource::new(&html, "https://example.test/vertical-inset.html")
        .map_err(|error| error.to_string())?;
    let viewport = HtmlBrowserViewport::new(VIEWPORT_WIDTH, VIEWPORT_HEIGHT, 1.0)
        .map_err(|error| error.to_string())?;
    HtmlBrowserSession::new(source, viewport).map_err(|error| error.to_string())
}

fn frame(session: &HtmlBrowserSession) -> Result<&crate::HtmlBrowserFrame, String> {
    session
        .latest_frame()
        .ok_or_else(|| "missing vertical inset frame".to_owned())
}

#[derive(Clone, Copy)]
enum Color {
    Red,
    Blue,
}

fn colored_pixels(frame: &crate::HtmlBrowserFrame, color: Color) -> Vec<(u32, u32)> {
    (0..frame.viewport.height)
        .flat_map(|y| (0..frame.viewport.width).map(move |x| (x, y)))
        .filter(|&(x, y)| {
            let index = (y as usize * frame.viewport.width as usize + x as usize) * CHANNEL_COUNT;
            let Some(pixel) = frame.pixels.get(index..index + CHANNEL_COUNT) else {
                return false;
            };
            match color {
                Color::Red => pixel[0] > pixel[2].saturating_add(10),
                Color::Blue => pixel[2] > pixel[0].saturating_add(10),
            }
        })
        .collect()
}
