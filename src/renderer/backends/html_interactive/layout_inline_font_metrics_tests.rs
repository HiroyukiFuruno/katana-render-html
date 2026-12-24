use super::super::atomic_metrics::inline_box_metrics;
use super::{CssStyle, DetailsContext, HtmlBrowserViewport, HtmlDocumentNode, HtmlLayoutRenderer};
use std::collections::HashMap;

#[path = "layout_inline_font_test_support.rs"]
mod font_fixture;
use font_fixture::{
    CHROME_INLINE_VIEWPORT, STATUS_BADGE_ID, inline_status_fixture, inline_text_height,
    inline_text_height_at_width, strong_text_node, styled_inline_node,
};

const INLINE_FLEX_BASELINE_AVAILABLE_WIDTH: f32 = 200.0;

#[test]
fn inline_flex_badge_and_smaller_second_line_preserve_parent_strut() {
    let (style, nodes) = inline_status_fixture();
    let mut renderer = HtmlLayoutRenderer::new(CHROME_INLINE_VIEWPORT, 0.0, &HashMap::new(), None);
    let height = renderer.render_nodes(&nodes, 0.0, 0.0, 376.0, &style, DetailsContext::NONE);
    assert_eq!(height, 41.171875);
    let badge_box = renderer
        .element_boxes
        .iter()
        .find(|element| element.node_id == STATUS_BADGE_ID);
    assert_eq!(badge_box.map(|element| element.y), Some(1.0));
}

#[test]
fn parsed_inline_flex_safety_preserves_baseline_metrics() -> Result<(), String> {
    let alignments = [
        (None, 13.0),
        (Some("center"), 26.0),
        (Some("unsafe center"), 26.0),
        (Some("safe center"), 13.0),
        (Some("end"), 39.0),
        (Some("unsafe end"), 39.0),
        (Some("safe end"), 13.0),
        (Some("flex-end"), 39.0),
        (Some("unsafe flex-end"), 39.0),
        (Some("safe flex-end"), 13.0),
    ];
    for (alignment, expected_baseline) in alignments {
        assert_inline_flex_baseline_case(alignment, expected_baseline)?;
    }
    Ok(())
}

fn assert_inline_flex_baseline_case(
    alignment: Option<&str>,
    expected_baseline: f32,
) -> Result<(), String> {
    let alignment_style = match alignment {
        Some(value) => format!(";align-items:{value}"),
        None => String::new(),
    };
    let node = styled_inline_node(
        1,
        &format!(
            "display:inline-flex;height:40px;border:1px solid;padding:2px 8px;font-family:Arial;font-size:10px;line-height:14px{alignment_style}"
        ),
        "Alpha",
    );
    let metrics = inline_box_metrics(
        &node,
        &CssStyle::browser_default(),
        INLINE_FLEX_BASELINE_AVAILABLE_WIDTH,
    )
    .ok_or_else(|| format!("missing inline flex metrics for {alignment:?}"))?;
    assert_eq!(metrics.height, 46.0);
    assert_eq!(metrics.baseline, expected_baseline, "{alignment:?}");
    Ok(())
}

#[test]
fn mixed_weight_inline_line_preserves_chrome_font_extents() {
    let strong = strong_text_node("概要：");
    let text = HtmlDocumentNode::Text("日本語本文".to_string());
    assert_eq!(inline_text_height(&[strong.clone(), text.clone()]), 20.75);
    assert_eq!(inline_text_height(&[text, strong]), 20.75);
    assert_eq!(
        inline_text_height(&[strong_text_node("概要：日本語本文")]),
        19.75
    );
    assert_eq!(
        inline_text_height(&[HtmlDocumentNode::Text("概要：日本語本文".to_string())]),
        19.75
    );
}

#[test]
fn wrapped_inline_lines_use_only_the_font_extents_present_on_each_line() {
    let text = "長い日本語本文を確認するための文章です。幅に合わせて三行へ折り返します。追加の説明を続けます。";
    let nodes = [
        strong_text_node("概要："),
        HtmlDocumentNode::Text(text.to_string()),
    ];
    assert_eq!(inline_text_height_at_width(&nodes, 240.0), 60.25);
    let nodes = [
        strong_text_node(
            "三行分の長い日本語本文を確認するための文章です。幅に合わせて折り返します。",
        ),
        HtmlDocumentNode::Text("平文の追記です。".to_string()),
    ];
    assert_eq!(inline_text_height_at_width(&nodes, 240.0), 60.25);
}

#[test]
fn inline_font_size_changes_expand_the_used_line_box() {
    let mut strong = strong_text_node("概要：");
    if let HtmlDocumentNode::Element { attributes, .. } = &mut strong {
        attributes.push(("style".to_string(), "font-size:14px".to_string()));
    }
    let nodes = [strong, HtmlDocumentNode::Text("日本語本文".to_string())];
    assert_eq!(inline_text_height_at_width(&nodes, 240.0), 23.796875);
}
