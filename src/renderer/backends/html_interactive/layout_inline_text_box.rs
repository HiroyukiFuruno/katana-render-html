use super::{AtomicLineMetrics, CssStyle, HtmlDocumentNode, InlineMeasurement};
use crate::renderer::backends::html_interactive::{
    constants::MIN_LAYOUT_WIDTH,
    document::{node_text, wrap_text_with_style},
    style::CssVerticalAlign,
};
use taffy::style::{AlignItems, AlignItemsKeyword, Display};

#[cfg(test)]
#[path = "layout_inline_flex_alignment_tests.rs"]
mod alignment_tests;

pub(super) fn measure(
    node: &HtmlDocumentNode,
    inherited: &CssStyle,
    available: f32,
) -> Option<AtomicLineMetrics> {
    let HtmlDocumentNode::Element {
        tag,
        attributes,
        children,
        ..
    } = node
    else {
        return None;
    };
    if children.is_empty()
        || !children
            .iter()
            .all(|node| matches!(node, HtmlDocumentNode::Text(_)))
    {
        return None;
    }
    let mut style = CssStyle::from_element(tag, attributes, inherited);
    if !style.inline_block || style.is_out_of_flow() {
        return None;
    }
    let flex = style.display == Display::Flex;
    if !flex
        && (!style.inline_atomic
            || style.display != Display::Block
            || style.vertical_align != CssVerticalAlign::Baseline
            || matches!(tag.as_str(), "button" | "input" | "select" | "textarea"))
    {
        return None;
    }
    let text = node_text(children);
    if text.is_empty() {
        return None;
    }
    style.resolve_margin_against_inline_size(available);
    style.resolve_text_line_height(children);
    let style = &style;
    let width = InlineMeasurement::inline_element_width(children, style, available);
    let outer_width = width - style.margin_left - style.margin_right;
    let lines = wrap_text_with_style(
        &text,
        style.content_width(outer_width).max(MIN_LAYOUT_WIDTH),
        style,
    );
    let content_height = lines.len() as f32 * style.line_height;
    let height = outer_height(style, content_height);
    let margin_height = style.margin_top + height + style.margin_bottom;
    // CSS 2.2 §10.8.1。通常は最終行、overflow が visible 以外なら下マージン端を揃える。
    let baseline = if flex {
        style.margin_top
            + text_baseline(&text, style)?
            + flex_cross_alignment(style, height, content_height)
    } else if style.clips_overflow() || lines.is_empty() {
        margin_height
    } else {
        style.margin_top + content_height - style.line_height + text_baseline(lines.last()?, style)?
    };
    Some(AtomicLineMetrics {
        width,
        height: margin_height,
        baseline,
    })
}

fn outer_height(style: &CssStyle, content_height: f32) -> f32 {
    let preferred = style.height.map_or_else(
        || style.intrinsic_outer_height(content_height),
        |height| style.outer_height(height),
    );
    style
        .max_height
        .map_or(preferred, |max| preferred.min(style.outer_height(max)))
        .max(style.minimum_outer_height())
}

fn flex_cross_alignment(style: &CssStyle, height: f32, content_height: f32) -> f32 {
    let extra = (style.content_height(height) - content_height).max(0.0);
    /* WHY: 安全指定で従来の位置を変えないため、safe 指定は独自のベースライン補正に含めない。 */
    match style
        .align_items
        .filter(|alignment| !alignment.is_safe())
        .map(AlignItems::keyword)
    {
        Some(AlignItemsKeyword::Center) => extra / 2.0,
        Some(AlignItemsKeyword::End | AlignItemsKeyword::FlexEnd) => extra,
        _ => 0.0,
    }
}

fn text_baseline(text: &str, style: &CssStyle) -> Option<f32> {
    style
        .line_baseline(text)
        .map(|baseline| style.border_top_width() + style.padding_top + baseline)
}
