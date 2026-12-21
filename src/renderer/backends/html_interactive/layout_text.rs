use super::super::html_document::HtmlDocumentNode;
use super::constants::MIN_LAYOUT_WIDTH;
use super::document::{WrappedTextLine, wrap_text_with_style_metadata};
use super::layout::HtmlLayoutRenderer;
use super::layout_paint_lines::WrappedLineLayout;
use super::style::{CssStyle, CssWhiteSpace};
use super::text_metrics::text_width;
use super::types::{HitTarget, HitTargetKind};

impl HtmlLayoutRenderer {
    pub(super) fn render_link(
        &mut self,
        node_id: u64,
        children: &[HtmlDocumentNode],
        x: f32,
        y: f32,
        width: f32,
        style: &CssStyle,
    ) -> f32 {
        let style = link_style(style);
        let text = match style.white_space {
            CssWhiteSpace::Normal | CssWhiteSpace::NoWrap => normalized_link_text(children),
        };
        let start = y + style.margin_top;
        let box_x = x + style.margin_left;
        let available = (width - style.margin_left - style.margin_right).max(MIN_LAYOUT_WIDTH);
        let box_width = text_box_width(&text, available, &style);
        let lines = wrap_text_with_style_metadata(&text, style.content_width(box_width), &style);
        let height = self.paint_wrapped_box(&lines, box_x, start, box_width, &style);
        self.hit_targets.push(HitTarget {
            node_id,
            x: box_x,
            y: start,
            width: box_width,
            height,
            kind: HitTargetKind::Click,
        });
        start + height + style.margin_bottom
    }

    pub(super) fn render_text(
        &mut self,
        text: &str,
        x: f32,
        y: f32,
        width: f32,
        style: &CssStyle,
    ) -> f32 {
        let text = collapsed_anonymous_text(text);
        if text.is_empty() {
            return y;
        }
        let lines = wrap_text_with_style_metadata(&text, width, style);
        let layout = WrappedLineLayout::new(&lines, style);
        self.paint_wrapped_text_lines(&layout, x, width, y + style.font_size);
        y + layout.height
    }

    fn paint_wrapped_box(
        &mut self,
        lines: &[WrappedTextLine],
        x: f32,
        start: f32,
        width: f32,
        style: &CssStyle,
    ) -> f32 {
        let layout = WrappedLineLayout::new(lines, style);
        let height = text_box_height(layout.height, style);
        self.paint_box(x, start, width, height, style);
        let content_x = x + style.border_left_width() + style.padding_left;
        let content_width = style.content_width(width).max(MIN_LAYOUT_WIDTH);
        self.paint_wrapped_text_lines(
            &layout,
            content_x,
            content_width,
            start + style.border_top_width() + style.padding_top + style.font_size,
        );
        height
    }
}

pub(super) fn collapsed_anonymous_text(text: &str) -> String {
    /* WHY: 匿名flex itemのHTML整形用改行は、CSS normal/nowrapでは強制改行にならない。 */
    text.split([' ', '\t', '\n', '\r', '\u{000c}'])
        .filter(|part| !part.is_empty())
        .collect::<Vec<_>>()
        .join(" ")
}

fn normalized_link_text(nodes: &[HtmlDocumentNode]) -> String {
    let mut current_line = String::new();
    let mut completed_lines = Vec::new();
    for node in nodes {
        append_link_text(node, &mut current_line, &mut completed_lines);
    }
    completed_lines.push(current_line);
    completed_lines
        .into_iter()
        .map(|line| collapsed_anonymous_text(&line))
        .collect::<Vec<_>>()
        .join("\n")
}

pub(super) fn link_intrinsic_content_width(nodes: &[HtmlDocumentNode], style: &CssStyle) -> f32 {
    forced_line_text_width(&normalized_link_text(nodes), style)
}

fn append_link_text(
    node: &HtmlDocumentNode,
    current_line: &mut String,
    completed_lines: &mut Vec<String>,
) {
    match node {
        HtmlDocumentNode::Text(value) => {
            current_line.push_str(value);
        }
        HtmlDocumentNode::Element { tag, .. } if tag == "br" => {
            completed_lines.push(std::mem::take(current_line));
        }
        HtmlDocumentNode::Element { children, .. } => {
            for child in children {
                append_link_text(child, current_line, completed_lines);
            }
        }
    }
}

pub(super) fn is_css_whitespace(character: char) -> bool {
    matches!(character, ' ' | '\t' | '\n' | '\r' | '\u{000c}')
}

pub(super) fn collapsed_inline_whitespace(text: &str) -> String {
    let mut normalized = collapsed_anonymous_text(text);
    if text.chars().next().is_some_and(is_css_whitespace) {
        normalized.insert(0, ' ');
    }
    if !normalized.is_empty()
        && text.chars().next_back().is_some_and(is_css_whitespace)
        && !normalized.ends_with(' ')
    {
        normalized.push(' ');
    }
    normalized
}

fn text_box_width(text: &str, available: f32, style: &CssStyle) -> f32 {
    let explicit = style.box_width(available).min(available);
    if !style.inline_block || style.width.is_some() || style.max_width.is_some() {
        return explicit.max(MIN_LAYOUT_WIDTH);
    }
    let content = forced_line_text_width(text, style);
    style
        .intrinsic_outer_width(content)
        .min(available)
        .max(MIN_LAYOUT_WIDTH)
}

fn forced_line_text_width(text: &str, style: &CssStyle) -> f32 {
    text.split('\n')
        .map(|line| text_width(line, style))
        .fold(0.0, f32::max)
}

fn text_box_height(content_height: f32, style: &CssStyle) -> f32 {
    style.height.map_or_else(
        || {
            style
                .intrinsic_outer_height(content_height)
                .max(style.minimum_outer_height())
        },
        |height| style.outer_height(height).max(style.minimum_outer_height()),
    )
}

fn link_style(style: &CssStyle) -> CssStyle {
    let mut style = style.clone();
    if !style.explicit_color {
        style.color = "#0000ee".to_string();
    }
    if !style.explicit_text_decoration {
        style.underline = true;
    }
    style
}

#[cfg(test)]
#[path = "layout_text_tests.rs"]
mod tests;

#[cfg(test)]
#[path = "layout_anchor_geometry_tests.rs"]
mod anchor_geometry_tests;
