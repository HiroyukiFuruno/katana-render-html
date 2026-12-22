use super::{CssStyle, apply_control_typography, button_style, button_width, ua_control_style};
use crate::renderer::backends::html_document::HtmlDocumentNode;

#[test]
fn focused_input_respects_author_border_and_outline() {
    for (value, expected) in [("none", "#767676"), ("3px solid invalid-color", "#0969da")] {
        let mut style = CssStyle::browser_default();
        style.apply("outline", value);
        let result = super::input_style(&style, true);
        assert_eq!(result.border.as_deref(), Some(expected));
        assert_eq!(style.outline.is_some(), value == "none");
    }
    let mut style = CssStyle::browser_default();
    style.apply("border", "2px solid red");
    assert_eq!(
        super::input_style(&style, true).border.as_deref(),
        Some("red")
    );
}

#[test]
fn button_style_keeps_an_explicit_background() {
    let style = CssStyle {
        background: Some("#123456".to_string()),
        explicit_background: true,
        ..CssStyle::browser_default()
    };

    assert_eq!(button_style(&style).background.as_deref(), Some("#123456"));
}

#[test]
fn ua_control_typography_is_used_only_without_author_typography() {
    let inherited = CssStyle::browser_default();
    let ua_input = CssStyle::from_element("input", &[], &inherited);
    let ua_input = ua_control_style(&ua_input);
    assert_eq!(
        ua_input.font_family,
        super::SvgRasterizeOps::html_control_arial_family()
    );
    assert!((ua_input.font_size - 13.3333).abs() < 0.001);

    let authored = CssStyle::from_element(
        "input",
        &[("style".to_string(), "font: 20px Inter".to_string())],
        &inherited,
    );
    let authored = ua_control_style(&authored);
    assert_eq!(authored.font_family, "Inter");
    assert_eq!(authored.font_size, 20.0);
}

#[test]
fn arial_compatible_controls_preserve_the_authored_font_size() {
    let mut authored = CssStyle::from_element(
        "input",
        &[("style".into(), "font: 20px 'Arial'".into())],
        &CssStyle::browser_default(),
    );
    apply_control_typography(&mut authored, "Arial, sans-serif");
    assert_eq!(authored.font_family, "Arial, sans-serif");
    assert_eq!(authored.font_size, 20.0);
}

#[test]
fn button_ua_box_metrics_include_padding_and_border() {
    let style = button_style(&CssStyle::browser_default());
    assert_eq!(style.padding_left, 6.0);
    assert_eq!(style.padding_right, 6.0);
    assert_eq!(style.border_width, 2.0);
    assert_eq!(style.border_left_width(), 2.0);
    assert_eq!(style.border_right_width(), 2.0);

    let children = [HtmlDocumentNode::Text("保存".to_string())];
    let width = button_width(&children, 1_000.0, &style);
    #[cfg(target_os = "linux")]
    let expected_width = 42.65625;
    #[cfg(not(target_os = "linux"))]
    let expected_width = 42.6666;
    assert!(
        (width - expected_width).abs() < 0.01,
        "unexpected UA button width: {width}"
    );
}

#[test]
fn button_author_zero_padding_is_preserved() {
    let inherited = CssStyle::browser_default();
    let authored = CssStyle::from_element(
        "button",
        &[("style".to_string(), "padding:0;border:0".to_string())],
        &inherited,
    );
    let style = button_style(&authored);
    assert_eq!(style.padding_left, 0.0);
    assert_eq!(style.padding_right, 0.0);
    assert_eq!(style.border_width, 0.0);
}

#[test]
fn authored_arial_keeps_its_css_value_and_uses_the_document_language() {
    let mut style = CssStyle::from_element(
        "input",
        &[
            ("lang".into(), "ja".into()),
            ("style".into(), "font: 20px 'Arial'".into()),
        ],
        &CssStyle::browser_default(),
    );
    let family = style.font_family.clone();
    apply_control_typography(&mut style, "Arial");
    let localized =
        super::SvgRasterizeOps::resolve_html_font_family(Some("Arial, sans-serif"), Some("ja"));
    assert_eq!(style.font_size, 20.0);
    assert_eq!(style.font_family, family);
    assert_eq!(
        style.used_font_family(),
        localized.as_deref().unwrap_or(&family)
    );
}

#[test]
fn form_controls_measure_the_paint_family_before_layout() {
    let root = CssStyle::browser_default();
    let styled = |tag: &str, font: &str, lang: &str| {
        CssStyle::from_element(
            tag,
            &[
                ("lang".into(), lang.into()),
                (
                    "style".into(),
                    format!("font-family: {font};font-size: 13px"),
                ),
            ],
            &root,
        )
    };
    for tag in ["button", "input", "select", "textarea"] {
        for lang in ["ja-JP", "en"] {
            let mut control = styled(tag, "Arial", lang);
            assert_eq!(control.font_family, "Arial");
            let painted = ua_control_style(&control);
            if super::SvgRasterizeOps::html_control_arial_family() == "Arial" {
                assert_eq!(control.line_metric_style("Toggle").family, "Arial");
                assert_eq!(
                    control.line_metric_style("実行").family,
                    painted.used_font_family()
                );
                assert_eq!(
                    control.line_metric_style("Go実行").family,
                    painted.used_font_family()
                );
                assert_eq!(control.line_metrics("実行"), painted.line_metrics("実行"));
                let child = CssStyle::from_element("span", &[], &control);
                assert_eq!(child.line_metric_style("実行").family, "Arial");
                control.set_font_family("Georgia".into());
                assert_eq!(control.line_metric_style("実行").family, "Georgia");
            }
            assert_eq!(styled(tag, "Georgia", lang).used_font_family(), "Georgia");
        }
    }
    assert_eq!(styled("span", "Arial", "ja").used_font_family(), "Arial");
}
