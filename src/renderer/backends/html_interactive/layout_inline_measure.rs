use super::super::super::html_document::HtmlDocumentNode;
use super::super::constants::MIN_LAYOUT_WIDTH;
use super::super::document::node_text;
use super::super::style::CssStyle;
use super::super::text_metrics::text_width;

#[path = "layout_inline_measure_alignment.rs"]
mod alignment;

pub(in crate::renderer::backends::html_interactive) struct InlineMeasurement;

impl InlineMeasurement {
    pub(super) fn is_positioned_image(node: &HtmlDocumentNode, inherited: &CssStyle) -> bool {
        matches!(node, HtmlDocumentNode::Element { tag, attributes, .. }
            if tag == "img" && CssStyle::from_element(tag, attributes, inherited).is_out_of_flow())
    }

    pub(in crate::renderer::backends::html_interactive) fn node_width(
        node: &HtmlDocumentNode,
        inherited: &CssStyle,
        available: f32,
    ) -> Option<f32> {
        match node {
            HtmlDocumentNode::Text(text) => Some(Self::text_width(text, inherited).min(available)),
            HtmlDocumentNode::Element {
                tag,
                attributes,
                children,
                ..
            } => Self::element_width(tag, attributes, children, inherited, available),
        }
    }

    fn element_width(
        tag: &str,
        attributes: &[(String, String)],
        children: &[HtmlDocumentNode],
        inherited: &CssStyle,
        available: f32,
    ) -> Option<f32> {
        let mut style = CssStyle::from_element(tag, attributes, inherited);
        style.resolve_margin_against_inline_size(available);
        style.resolve_text_line_height(children);
        if !style.inline_block || style.display == taffy::style::Display::None {
            return None;
        }
        if !style.explicit_width {
            let margins = style.margin_left + style.margin_right;
            if tag == "input"
                && super::super::layout_input::uses_native_text_input_frame(attributes)
            {
                let width =
                    super::super::layout_input::text_input_width(attributes, &style, available);
                return Some((width + margins).max(MIN_LAYOUT_WIDTH));
            }
            if tag == "button" {
                use super::super::control_style::{button_style, button_width};
                let width = button_width(
                    children,
                    (available - margins).max(MIN_LAYOUT_WIDTH),
                    &button_style(&style),
                );
                return Some((width + margins).max(MIN_LAYOUT_WIDTH));
            }
        }
        if tag == "img" {
            // None はブロック境界を表す。絶対・固定配置でも描画経路を保つ。
            if style.is_out_of_flow() {
                return Some(0.0);
            }
            return super::super::layout_media::inline_image_dimensions(
                attributes, &style, available,
            )
            .map(|(width, _)| width);
        }
        if tag == "a" && style.width.is_none() && style.max_width.is_none() {
            let box_width = style.intrinsic_outer_width(
                super::super::layout_text::link_intrinsic_content_width(children, &style),
            );
            return Some(
                (box_width + style.margin_left + style.margin_right)
                    .min(available)
                    .max(MIN_LAYOUT_WIDTH),
            );
        }
        Some(Self::inline_element_width(children, &style, available))
    }

    pub(super) fn inline_element_width(
        children: &[HtmlDocumentNode],
        style: &CssStyle,
        available: f32,
    ) -> f32 {
        let available_box =
            (available - style.margin_left - style.margin_right).max(MIN_LAYOUT_WIDTH);
        let box_width = Self::content_box_width(children, style, available_box);
        (box_width + style.margin_left + style.margin_right)
            .min(available)
            .max(MIN_LAYOUT_WIDTH)
    }

    pub(in crate::renderer::backends::html_interactive) fn content_box_width(
        children: &[HtmlDocumentNode],
        style: &CssStyle,
        available: f32,
    ) -> f32 {
        if style.width.is_some() || style.max_width.is_some() {
            style.box_width(available)
        } else {
            let content = children
                .iter()
                .map(|child| {
                    Self::node_width(child, style, available).unwrap_or_else(|| {
                        Self::text_width(&node_text(std::slice::from_ref(child)), style)
                    })
                })
                .sum::<f32>();
            style.intrinsic_outer_width(content)
        }
    }

    pub(in crate::renderer::backends::html_interactive) fn text_width(
        text: &str,
        style: &CssStyle,
    ) -> f32 {
        text_width(
            &super::super::layout_text::collapsed_inline_whitespace(text),
            style,
        )
    }

    pub(super) fn visible_line<'a>(line: &'a str, style: &CssStyle) -> (f32, &'a str) {
        let visible = line.trim_start_matches(super::super::layout_text::is_css_whitespace);
        let leading = &line[..line.len() - visible.len()];
        (text_width(leading, style), visible)
    }
}

#[cfg(test)]
#[path = "layout_inline_measure_tests.rs"]
mod tests;
