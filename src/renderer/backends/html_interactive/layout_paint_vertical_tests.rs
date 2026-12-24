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

#[cfg(target_os = "macos")]
#[test]
fn upright_japanese_system_ui_uses_the_same_origin_as_the_selected_body_face() {
    use crate::markdown::svg_rasterize::{HtmlFontFrameCache, SvgRasterizeOps};

    HtmlFontFrameCache::default().with_frame(|| {
        SvgRasterizeOps::with_html_font_render_scope(|| {
            let origin = |family: &str| {
                let style = CssStyle::from_element(
                    "p",
                    &[
                        ("lang".into(), "ja".into()),
                        (
                            "style".into(),
                            format!("writing-mode:vertical-rl;font-family:{family};font-size:16px"),
                        ),
                    ],
                    &CssStyle::browser_default(),
                );
                let width = text_width("縦", &style);
                super::vertical_text_origin("縦", CENTER_X, TOP_Y, width, &style, false)
            };
            let actual = origin("system-ui, sans-serif");
            let expected = origin("system-ui, Hiragino Kaku Gothic ProN, sans-serif");
            assert_eq!(actual, expected);
            assert_eq!(actual.0, CENTER_X - 8.0);
        });
    });
}

#[test]
fn upright_text_is_centered_and_scroll_adjusted() {
    let mut renderer = renderer();
    let style = CssStyle::browser_default();
    renderer.scroll_x = SCROLL_X;
    renderer.paint_vertical_text("日", CENTER_X, TOP_Y, &style, false);
    let expected_x = CENTER_X - SCROLL_X - text_width("日", &style) / 2.0;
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
fn vertical_upright_glyph_keeps_column_center_for_different_primary_fonts() {
    for family in ["serif", "sans-serif", "system-ui,sans-serif"] {
        for size in [14, 16, 20, 24, 28] {
            let style = CssStyle::from_element(
                "p",
                &[(
                    "style".into(),
                    format!(
                        "writing-mode:vertical-rl;font-family:{family};font-size:{size}px;line-height:32px"
                    ),
                )],
                &CssStyle::browser_default(),
            );
            let width = text_width("漢", &style);
            let (x, _) = super::vertical_text_origin("漢", CENTER_X, TOP_Y, width, &style, false);
            assert!(
                (x + width / 2.0 - CENTER_X).abs() < 0.001,
                "{family} {size}px"
            );
        }
    }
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
fn upright_missing_font_metrics_uses_the_em_height() {
    let style = CssStyle::browser_default();
    let origin = super::vertical_text_origin("", CENTER_X, TOP_Y, 0.0, &style, false);
    assert_eq!(origin, (CENTER_X, TOP_Y + style.font_size));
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
fn vertical_glyph_keeps_its_fractional_column_center_with_uneven_leading() {
    for (line_height, font_size) in [(14.0, 14.0), (14.390625, 14.0), (14.0, 13.0), (11.5, 14.0)] {
        let mut style = CssStyle::browser_default();
        style.font_size = font_size;
        style.line_height = line_height;
        let center = CENTER_X + line_height / 2.0;
        let width = text_width("日", &style);
        let (x, _) = super::vertical_text_origin("日", center, TOP_Y, width, &style, false);
        assert!((x + width / 2.0 - center).abs() < 0.001, "{line_height}");
    }
}

#[test]
fn vertical_upright_baseline_uses_the_actual_face_in_the_em_box() {
    for (metrics, expected) in [
        ((11.0, 3.0), 12.0),
        ((11.0, 1.0), 13.0),
        ((10.0, 2.0), 12.0),
        ((9.0, 3.0), 11.0),
    ] {
        assert_eq!(super::upright_baseline(16.0, Some(metrics)), expected);
    }
}
