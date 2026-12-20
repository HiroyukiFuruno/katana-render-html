use crate::renderer::backends::html_browser::HtmlBrowserViewport;
use crate::renderer::backends::html_interactive::layout::HtmlLayoutRenderer;
use crate::renderer::backends::html_interactive::style::CssStyle;
use crate::renderer::backends::html_interactive::text_metrics::text_width;
use std::collections::HashMap;

const VIEWPORT_WIDTH: u32 = 320;
const VIEWPORT_HEIGHT: u32 = 240;
const CENTER_X: f32 = 60.0;
const TOP_Y: f32 = 20.0;
const SCROLL_X: f32 = 2.0;
const SCROLL_Y: f32 = 5.0;

#[test]
fn upright_text_is_centered_and_scroll_adjusted() {
    let mut renderer = renderer();
    let style = CssStyle::browser_default();
    renderer.scroll_x = SCROLL_X;
    renderer.paint_vertical_text("日", CENTER_X, TOP_Y, &style, false);
    let expected_x = CENTER_X - SCROLL_X - text_width("日", &style) / 2.0
        + super::upright_offsets("日", &style).0;
    assert!(renderer.svg.contains(&format!("<text x=\"{expected_x}\"")));
    assert!(!renderer.svg.contains("rotate("));
    assert_eq!(
        renderer.svg.contains("id=\"krr-html-text-1\""),
        cfg!(target_os = "macos"),
    );
}

#[test]
fn line_height_changes_column_spacing_without_moving_the_first_upright_glyph_down() {
    let position = |line_height: &str| {
        let mut renderer = renderer();
        let style = CssStyle::from_element(
            "p",
            &[(
                "style".into(),
                format!("writing-mode:vertical-rl;font-size:16px;line-height:{line_height}"),
            )],
            &CssStyle::browser_default(),
        );
        let start = renderer.svg.len();
        renderer.paint_vertical_text("漢", CENTER_X, TOP_Y, &style, false);
        let glyph = &renderer.svg[start..];
        let doc = roxmltree::Document::parse(glyph).expect("vertical glyph SVG");
        doc.descendants()
            .find(|n| n.has_tag_name("text"))
            .and_then(|n| n.attribute("y"))
            .expect("upright glyph origin")
            .to_owned()
    };
    assert_eq!(position("16px"), position("32px"));
    assert_eq!(position("normal"), position("16px"));
}

#[test]
fn sideways_text_rotates_whole_shaped_run_and_tracks_scroll() {
    let mut renderer = renderer();
    let style = CssStyle::browser_default();
    renderer.scroll_x = SCROLL_X;
    renderer.paint_vertical_text("AB", CENTER_X, TOP_Y, &style, true);
    assert!(renderer.svg.contains("<g transform=\"rotate(90 58 15)\">"));
    assert!(renderer.svg.contains("AB"));
    assert_eq!(
        renderer.svg.contains("id=\"krr-html-text-1\""),
        cfg!(target_os = "macos"),
    );
}

#[test]
fn empty_vertical_run_does_not_emit_a_text_node() {
    let mut renderer = renderer();
    let initial = renderer.svg.clone();
    renderer.paint_vertical_text("", CENTER_X, TOP_Y, &CssStyle::browser_default(), true);
    assert_eq!(renderer.svg, initial);
}

#[test]
fn upright_center_offset_uses_zero_when_text_has_no_font_metrics() {
    let style = CssStyle::browser_default();
    assert_eq!(super::upright_offsets("", &style), (0.0, style.font_size));
}

fn renderer() -> HtmlLayoutRenderer {
    let viewport = HtmlBrowserViewport {
        width: VIEWPORT_WIDTH,
        height: VIEWPORT_HEIGHT,
        device_scale_factor: 1.0,
    };
    HtmlLayoutRenderer::new(viewport, SCROLL_Y, &HashMap::new(), None)
}

#[test]
fn vertical_central_baseline_retains_fractional_half_leading() {
    for (line_height, font_height, expected) in [
        (14.0, 14.0, 0.0),
        (14.390625, 14.0, 0.1953125),
        (14.0, 13.0, 0.5),
        (11.5, 14.0, 0.75),
    ] {
        assert_eq!(
            super::central_baseline_rounding(line_height, font_height),
            expected
        );
    }
}

#[test]
fn upright_fallback_uses_face_central_baseline_relative_to_primary() {
    assert_eq!(
        super::fallback_baseline_adjustment((11.0, 3.0), (11.0, 1.0)),
        1.0
    );
    assert_eq!(
        super::fallback_baseline_adjustment((11.0, 1.0), (11.0, 1.0)),
        0.0
    );
    assert_eq!(
        super::fallback_baseline_adjustment((10.0, 2.0), (9.0, 3.0)),
        -1.0
    );
}
