use super::CssStyle;

#[test]
fn normal_text_with_emphasis_uses_the_faces_on_the_line() -> Result<(), String> {
    use crate::renderer::backends::html_document::HtmlDocumentNode;

    let mut parent = CssStyle::browser_default();
    let bold = CssStyle::from_element("strong", &[], &parent);
    let line = |style: &CssStyle, text| {
        style
            .line_metrics(text)
            .map(|(ascent, descent)| (ascent + descent).round())
            .ok_or("missing text metrics")
    };
    let expected = line(&parent, "Heading text")?.max(line(&bold, "Heading")?);
    // 親の別の行で解決した高さを、文字しかない新しい行の最小値にしない。
    parent.line_height = expected + 7.0;
    parent.resolve_text_line_height(&[
        HtmlDocumentNode::Element {
            node_id: 1,
            tag: "strong".into(),
            attributes: Vec::new(),
            children: vec![HtmlDocumentNode::Text("Heading".into())],
        },
        HtmlDocumentNode::Text(" text".into()),
    ]);
    assert_eq!(parent.line_height, expected);
    Ok(())
}

#[test]
fn normal_body_line_height_keeps_the_inherited_inline_strut() {
    use crate::renderer::backends::html_document::HtmlDocumentNode;

    let mut style = CssStyle::browser_default();
    style.resolve_text_line_height(&[
        HtmlDocumentNode::Text("名称".to_string()),
        HtmlDocumentNode::Element {
            node_id: 1,
            tag: "input".to_string(),
            attributes: Vec::new(),
            children: Vec::new(),
        },
    ]);

    assert_eq!(style.line_height, 22.0);
}

#[test]
fn inline_line_box_uses_the_tallest_control_and_text_item() {
    let mut style = CssStyle::browser_default();
    let children = tall_control_children();
    assert_eq!(
        CssStyle::inline_item_height(&children[0], &style, 0.0, style.line_height),
        Some(40.0)
    );
    assert_eq!(
        CssStyle::inline_line_box_height(&children, &style, style.line_height, style.line_height),
        Some(40.0)
    );
    style.resolve_text_line_height(&children);

    assert_eq!(style.line_height, 40.0);
}

#[test]
fn only_out_of_flow_controls_leave_the_inline_line_box() {
    use crate::renderer::backends::html_document::HtmlDocumentNode;

    let style = CssStyle::browser_default();
    let relative = HtmlDocumentNode::Element {
        node_id: 3,
        tag: "input".to_string(),
        attributes: vec![(
            "style".to_string(),
            "height:40px;position:relative".to_string(),
        )],
        children: Vec::new(),
    };
    let absolute = HtmlDocumentNode::Element {
        node_id: 4,
        tag: "input".to_string(),
        attributes: vec![(
            "style".to_string(),
            "height:40px;position:absolute".to_string(),
        )],
        children: Vec::new(),
    };

    assert_eq!(
        CssStyle::inline_item_height(&relative, &style, 0.0, style.line_height),
        Some(40.0)
    );
    assert_eq!(
        CssStyle::inline_item_height(&absolute, &style, 0.0, style.line_height),
        None
    );
}

fn tall_control_children() -> [crate::renderer::backends::html_document::HtmlDocumentNode; 2] {
    use crate::renderer::backends::html_document::HtmlDocumentNode;

    [
        HtmlDocumentNode::Element {
            node_id: 1,
            tag: "input".to_string(),
            attributes: vec![("style".to_string(), "height:40px".to_string())],
            children: Vec::new(),
        },
        HtmlDocumentNode::Element {
            node_id: 2,
            tag: "input".to_string(),
            attributes: vec![("style".to_string(), "height:30px".to_string())],
            children: Vec::new(),
        },
    ]
}

#[test]
fn explicit_line_height_matches_chrome_used_layout_precision() {
    for (specified, expected) in [
        (29.6, 29.59375),
        (20.8, 20.796875),
        (40.0, 40.0),
        (26.656, 26.65625),
        (34.51, 34.515625),
        (20.01, 20.015625),
        (20.005, 20.0),
        (20.025, 20.03125),
    ] {
        let mut style = CssStyle::browser_default();
        style.normal_line_height = false;
        style.line_height_factor = None;
        style.line_height = specified;
        style.resolve_text_line_height(&[]);
        assert_eq!(style.line_height, expected);
        assert_eq!(style.line_height * 3.0, expected * 3.0);
    }
}

#[test]
fn unitless_line_height_uses_quantized_font_size_before_multiplication() {
    for (size, factor, expected) in [
        (11.62, 1.7, 19.75),
        (11.76, 1.7, 20.0),
        (20.3, 1.7, 34.5),
        (12.025, 1.7, 20.453125),
        (13.1, 1.65, 21.59375),
        (17.37, 1.7, 29.53125),
    ] {
        let mut style = CssStyle::browser_default();
        style.font_size = size;
        style.line_height = size * factor;
        style.line_height_factor = Some(factor);
        style.normal_line_height = false;
        style.resolve_text_line_height(&[]);
        assert_eq!(style.line_height, expected);
    }
}

#[cfg(target_os = "macos")]
#[test]
fn normal_text_line_and_baseline_follow_the_painted_japanese_face() {
    use crate::markdown::svg_rasterize::{HtmlFontFrameCache, SvgRasterizeOps};
    use crate::renderer::backends::html_document::HtmlDocumentNode;

    HtmlFontFrameCache::default().with_frame(|| {
        SvgRasterizeOps::with_html_font_render_scope(|| {
            let text = "配置・サイズ";
            for (size, weight, expected) in [(16, 400, 24.0), (32, 700, 48.0)] {
                let measured = |family: &str| {
                    let css =
                        format!("font-family:{family};font-size:{size}px;font-weight:{weight}");
                    let mut style = CssStyle::from_element(
                        "p",
                        &[("lang".into(), "ja".into()), ("style".into(), css)],
                        &CssStyle::browser_default(),
                    );
                    style.resolve_text_line_height(&[HtmlDocumentNode::Text(text.into())]);
                    (style.line_height, style.line_baseline(text))
                };
                let actual = measured("system-ui");
                assert_eq!(actual.0, expected);
                assert!(actual.1.is_some());
                assert_eq!(actual, measured("Hiragino Kaku Gothic ProN"));
            }
        })
    });
}
