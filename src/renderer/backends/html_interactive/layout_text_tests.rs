use super::super::super::html_browser::HtmlBrowserViewport;
use super::super::tests::test_error;
use super::{CssStyle, HtmlLayoutRenderer, collapsed_inline_whitespace, text_box_width};
use std::collections::HashMap;

#[test]
fn collapsed_inline_whitespace_preserves_the_spacing_between_nodes() {
    assert_eq!(collapsed_inline_whitespace("word\n \t"), "word ");
    assert_eq!(collapsed_inline_whitespace("\tword\n"), " word ");
    assert_eq!(collapsed_inline_whitespace("word"), "word");
}

#[test]
fn border_box_auto_link_height_includes_padding() {
    let style = CssStyle::from_attributes(
        &[(
            "style".to_string(),
            "display:block;box-sizing:border-box;padding:9px 10px;line-height:24px".to_string(),
        )],
        &CssStyle::browser_default(),
    );
    assert_eq!(super::text_box_height(24.0, &style), 42.0);
    let explicit = CssStyle::from_attributes(
        &[(
            "style".to_string(),
            "box-sizing:border-box;padding:9px 10px;line-height:24px;height:50px".to_string(),
        )],
        &CssStyle::browser_default(),
    );
    assert_eq!(super::text_box_height(24.0, &explicit), 50.0);
}

#[test]
fn paragraph_keeps_nested_strong_and_span_styles() -> Result<(), String> {
    let document = crate::renderer::backends::html_document::HtmlDocument::parse(
        "<p>Normal <strong>Important</strong> <span style='color: #ff0000'>Red</span></p>",
    );
    let nodes = document.interactive_nodes_with_styles(&HashMap::new());
    let viewport = HtmlBrowserViewport::new(320, 200, 1.0).map_err(test_error)?;
    let result = HtmlLayoutRenderer::render(&nodes, viewport, 0.0, &HashMap::new(), None)?;
    assert!(result.svg.contains("font-weight=\"700\""), "{}", result.svg);
    assert!(result.svg.contains("fill=\"#ff0000\""), "{}", result.svg);
    Ok(())
}

#[test]
fn inline_block_text_shrinks_to_content_and_respects_explicit_width() {
    let mut style = CssStyle::browser_default();
    style.inline_block = true;
    style.padding_left = 6.0;
    style.padding_right = 6.0;
    assert!(text_box_width("Open link", 300.0, &style) < 100.0);

    style.width = Some(super::super::style::CssLength::Px(140.0));
    assert_eq!(text_box_width("Open link", 300.0, &style), 152.0);
}

#[test]
fn empty_text_preserves_vertical_position() {
    let viewport = HtmlBrowserViewport {
        width: 100,
        height: 100,
        device_scale_factor: 1.0,
    };
    let mut renderer = HtmlLayoutRenderer::new(viewport, 0.0, &HashMap::new(), None);

    assert_eq!(
        renderer.render_text(" \n ", 0.0, 42.0, 100.0, &CssStyle::browser_default()),
        42.0
    );
}

#[test]
fn anonymous_text_collapses_source_indentation_without_removing_nonbreaking_spaces() {
    let viewport = HtmlBrowserViewport {
        width: 300,
        height: 100,
        device_scale_factor: 1.0,
    };
    let mut renderer = HtmlLayoutRenderer::new(viewport, 0.0, &HashMap::new(), None);
    let style = CssStyle::browser_default();
    let bottom = renderer.render_text("\n  Section\t title\n", 0.0, 0.0, 300.0, &style);
    assert_eq!(bottom, style.line_height);
    assert_eq!(renderer.svg.matches("<text ").count(), 1);
    assert!(renderer.svg.contains("Section title"));
    assert_eq!(super::collapsed_anonymous_text("A\u{a0}B"), "A\u{a0}B");
    assert_eq!(super::collapsed_anonymous_text("\u{a0}"), "\u{a0}");
}

#[test]
fn link_default_underline_respects_explicit_text_decoration_none() {
    let style = CssStyle::browser_default();
    assert!(super::link_style(&style).underline);

    let without_underline = CssStyle::from_attributes(
        &[("style".to_string(), "text-decoration: none".to_string())],
        &style,
    );
    assert!(!super::link_style(&without_underline).underline);
}

#[test]
fn test_error_preserves_real_invalid_viewport() -> Result<(), String> {
    super::super::tests::assert_invalid_viewport_error()
}
