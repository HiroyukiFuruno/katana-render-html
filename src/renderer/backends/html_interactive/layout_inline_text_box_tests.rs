use super::{CssStyle, HtmlDocumentNode, inline_box_metrics};

fn text_box(style: &str, text: &str) -> HtmlDocumentNode {
    HtmlDocumentNode::Element {
        node_id: 1,
        tag: "span".to_owned(),
        attributes: vec![("style".to_owned(), format!("display:inline-block;{style}"))],
        children: vec![HtmlDocumentNode::Text(text.to_owned())],
    }
}

fn style_for(style: &str) -> CssStyle {
    CssStyle::from_element(
        "span",
        &[("style".to_owned(), format!("display:inline-block;{style}"))],
        &CssStyle::browser_default(),
    )
}

#[test]
fn inline_text_box_uses_last_line_baseline_and_box_edges() -> Result<(), String> {
    let text = "Alpha";
    let declaration =
        "font-size:10px;line-height:20px;padding:3px 4px 5px;border:2px solid;margin:7px 11px";
    let style = style_for(declaration);
    let metrics = inline_box_metrics(
        &text_box(declaration, text),
        &CssStyle::browser_default(),
        200.0,
    )
    .ok_or("text inline-block must have atomic metrics")?;
    let expected_baseline = style.margin_top
        + style.border_top_width()
        + style.padding_top
        + style.line_baseline(text).ok_or("text baseline missing")?;

    assert_eq!(metrics.baseline, expected_baseline);
    assert_eq!(
        metrics.height,
        style.margin_top
            + style.line_height
            + style.padding_top
            + style.padding_bottom
            + style.border_top_width()
            + style.border_bottom_width()
            + style.margin_bottom
    );
    Ok(())
}

#[test]
fn overflow_hidden_text_box_reaches_the_lower_margin_edge() -> Result<(), String> {
    let text = "Alpha";
    let declaration = "font-size:10px;line-height:20px;padding:3px 4px 5px;border:2px solid;margin:7px 11px;overflow:hidden";
    let style = style_for(declaration);
    let metrics = inline_box_metrics(
        &text_box(declaration, text),
        &CssStyle::browser_default(),
        200.0,
    )
    .ok_or("clipped text inline-block must have atomic metrics")?;

    let lower_margin_edge = style.margin_top
        + style.border_top_width()
        + style.padding_top
        + style.line_height
        + style.padding_bottom
        + style.border_bottom_width()
        + style.margin_bottom;
    assert_eq!(metrics.height, lower_margin_edge);
    assert_eq!(metrics.baseline, lower_margin_edge);
    Ok(())
}

#[test]
fn inline_text_box_clamps_height_before_including_margins() -> Result<(), String> {
    for (minimum, content) in [(0, 24.0), (40, 40.0)] {
        let declaration = format!(
            "box-sizing:content-box;height:60px;max-height:24px;min-height:{minimum}px;\
             padding:3px 0 5px;border:2px solid;margin:7px 0 11px;overflow:hidden"
        );
        let metrics = inline_box_metrics(
            &text_box(&declaration, "Alpha"),
            &CssStyle::browser_default(),
            200.0,
        )
        .ok_or("missing constrained text box")?;
        let margin_edge = 7.0 + 2.0 + 3.0 + content + 5.0 + 2.0 + 11.0;
        assert_eq!(metrics.height, margin_edge, "min-height: {minimum}px");
        assert_eq!(metrics.baseline, margin_edge, "min-height: {minimum}px");
    }
    Ok(())
}

#[test]
fn multiline_text_box_uses_the_final_line_baseline() -> Result<(), String> {
    let text = "Alpha Beta Gamma Delta";
    let declaration = "font-size:10px;line-height:20px;width:32px;padding:2px 3px;border:1px solid";
    let style = style_for(declaration);
    let metrics = inline_box_metrics(
        &text_box(declaration, text),
        &CssStyle::browser_default(),
        200.0,
    )
    .ok_or("wrapped text inline-block must have atomic metrics")?;
    let line_baseline = style
        .line_baseline("Delta")
        .ok_or("final line baseline missing")?;
    let top = style.margin_top + style.border_top_width() + style.padding_top;

    let content = style.content_height(metrics.height);
    assert!(content >= style.line_height * 2.0);
    assert_eq!(
        metrics.baseline,
        top + content - style.line_height + line_baseline
    );
    Ok(())
}

#[test]
fn ordinary_inline_and_empty_text_boxes_are_not_atomic() {
    let inherited = CssStyle::browser_default();
    let ordinary = HtmlDocumentNode::Element {
        node_id: 2,
        tag: "span".to_owned(),
        attributes: vec![],
        children: vec![HtmlDocumentNode::Text("Alpha".to_owned())],
    };
    assert!(inline_box_metrics(&ordinary, &inherited, 200.0).is_none());
    assert!(inline_box_metrics(&text_box("", ""), &inherited, 200.0).is_none());
}

#[test]
fn out_of_flow_text_boxes_are_not_atomic() {
    let inherited = CssStyle::browser_default();
    for position in ["position:absolute", "position:fixed"] {
        assert!(inline_box_metrics(&text_box(position, "Alpha"), &inherited, 200.0).is_none());
    }
}
