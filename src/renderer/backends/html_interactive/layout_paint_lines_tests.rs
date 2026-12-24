use super::super::{
    document::{WrappedLineBreak, WrappedTextLine},
    layout::HtmlLayoutRenderer,
    style::{CssStyle, CssTextAlign},
    text_metrics::text_width,
};
use super::aligned_text_x;
use crate::renderer::backends::html_browser::HtmlBrowserViewport;
use crate::renderer::backends::html_interactive::tests::first_text_x;
use std::collections::HashMap;

#[test]
fn text_alignment_and_typography_attributes_are_written_to_svg() {
    let viewport = HtmlBrowserViewport {
        width: 400,
        height: 300,
        device_scale_factor: 1.0,
    };
    let mut renderer = HtmlLayoutRenderer::new(viewport, 0.0, &HashMap::new(), None);
    let lines = vec!["（JSC 案件）".to_string(), "x".to_string()];

    let end_style = typography_test_style();
    renderer.paint_text_lines(&lines, 10.0, 120.0, 24.0, &end_style);

    let expected_x = aligned_text_x("（JSC 案件）", 10.0, 120.0, &end_style);
    let text_attr = first_text_x(&renderer.svg);

    assert_eq!(text_attr, Some(expected_x));
    assert!(renderer.svg.contains(" font-weight=\"700\""));
    assert!(renderer.svg.contains(" font-style=\"italic\""));
    assert!(renderer.svg.contains(" text-decoration=\"underline\""));
    assert!(renderer.svg.contains(" dx=\""), "{}", renderer.svg);
    assert!(renderer.svg.contains(" letter-spacing=\"1\""));
    assert!(
        renderer
            .svg
            .contains(" font-feature-settings=\"&quot;palt&quot; 1\"")
    );
}

#[test]
fn justified_soft_wrap_uses_word_spacing_without_text_scaling() {
    let viewport = HtmlBrowserViewport {
        width: 400,
        height: 300,
        device_scale_factor: 1.0,
    };
    let mut renderer = HtmlLayoutRenderer::new(viewport, 0.0, &HashMap::new(), None);
    let mut style = CssStyle::browser_default();
    style.text_align = CssTextAlign::Justify;
    let lines = vec![WrappedTextLine {
        text: "one two".to_string(),
        break_kind: WrappedLineBreak::SoftWrap,
    }];
    let layout = super::WrappedLineLayout::new(&lines, &style);
    renderer.paint_wrapped_text_lines(&layout, 10.0, 120.0, 24.0);
    assert!(renderer.svg.contains(" word-spacing=\""));
    assert!(!renderer.svg.contains("textLength="));
}

fn typography_test_style() -> CssStyle {
    let mut style = CssStyle::browser_default();
    style.text_align = CssTextAlign::End;
    style.letter_spacing = 1.0;
    style.font_weight = 700;
    style.italic = true;
    style.underline = true;
    style.font_family =
        "\"Noto Sans JP\", \"Noto Sans CJK JP\", \"Hiragino Sans\", \"Yu Gothic\", sans-serif"
            .to_string();
    style.font_feature_settings = Some(r#""palt" 1"#.to_string());
    style
}

#[test]
fn alignment_center_uses_width_offset_and_start_keeps_origin() {
    let viewport = HtmlBrowserViewport {
        width: 320,
        height: 240,
        device_scale_factor: 1.0,
    };
    let mut renderer = HtmlLayoutRenderer::new(viewport, 0.0, &HashMap::new(), None);
    let mut style = CssStyle::browser_default();
    style.text_align = CssTextAlign::Center;
    let width = 100.0;
    let expected = aligned_text_x("ab", 5.0, width, &style);
    let text_width = text_width("ab", &style);
    assert_eq!(expected, 5.0 + (width - text_width).max(0.0_f32) / 2.0);
    renderer.paint_text_lines(&["ab".to_string()], 5.0, width, 24.0, &style);
    assert!(renderer.svg.contains("<text"));

    let mut start_style = CssStyle::browser_default();
    start_style.text_align = CssTextAlign::Start;
    let expected = aligned_text_x("ab", 5.0, width, &start_style);
    assert_eq!(expected, 5.0);
}

#[test]
fn font_style_helpers_emit_expected_markers() {
    let viewport = HtmlBrowserViewport {
        width: 10,
        height: 180,
        device_scale_factor: 1.0,
    };
    let mut renderer = HtmlLayoutRenderer::new(viewport, 2.0, &HashMap::new(), None);
    let style = CssStyle::browser_default();
    renderer.paint_text_line_with_word_spacing(
        "hello",
        2.0,
        12.0,
        &style,
        text_width("hello", &style),
        None,
    );
    assert!(renderer.svg.contains(" y=\"10\""));
    assert!(renderer.svg.contains(" textLength=\""));
}

#[test]
fn horizontal_text_snaps_only_the_painted_baseline_in_device_pixels() {
    for (scale, expected) in [(1.0, "105"), (2.0, "104.5")] {
        let viewport = HtmlBrowserViewport {
            width: 620,
            height: 900,
            device_scale_factor: scale,
        };
        let mut renderer = HtmlLayoutRenderer::new(viewport, 0.25, &HashMap::new(), None);
        let mut style = CssStyle::browser_default();
        style.text_baseline_offset = Some(style.font_size);
        renderer.paint_text_lines(&["Toggle panel".into()], 92.25, 200.0, 104.75, &style);
        assert!(
            renderer
                .svg
                .contains(&format!(r#"<text x="92.25" y="{expected}""#))
        );
        renderer.paint_text_line_with_word_spacing(
            "two words",
            41.25,
            424.69,
            &style,
            100.0,
            Some(0.25),
        );
        let wrapped_y = if scale == 1.0 { "424" } else { "424.5" };
        assert!(
            renderer
                .svg
                .contains(&format!(r#"<text x="41.25" y="{wrapped_y}""#))
        );
        assert_eq!(renderer.scroll_y, 0.25);
    }
}

#[test]
fn letter_spacing_keeps_the_native_glyph_width() {
    let viewport = HtmlBrowserViewport {
        width: 620,
        height: 900,
        device_scale_factor: 1.0,
    };
    for spacing in [0.952, -0.25] {
        let mut renderer = HtmlLayoutRenderer::new(viewport, 0.0, &HashMap::new(), None);
        let mut style = CssStyle::browser_default();
        style.letter_spacing = spacing;
        renderer.paint_text_lines(&["見出し".into()], 33.0, 200.0, 48.0, &style);
        assert!(
            renderer
                .svg
                .contains(&format!(r#"letter-spacing="{spacing}""#))
        );
        assert!(!renderer.svg.contains("textLength="));
        assert!(!renderer.svg.contains("lengthAdjust="));
    }
}
