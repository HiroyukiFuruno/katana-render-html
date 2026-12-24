use super::{CssStyle, CssWhiteSpace, HtmlDocumentNode, TableIntrinsic, inline_metrics};
use crate::renderer::backends::html_interactive::{
    layout_inline::{remember_pending_space, take_pending_space},
    layout_text::is_css_whitespace,
    text_metrics::text_width,
};

pub(super) fn min_content_width(children: &[HtmlDocumentNode], inherited: &CssStyle) -> f32 {
    let mut lines = vec![0.0];
    let mut pending = None;
    for child in children {
        append_width(
            child,
            &inline_metrics::child_style(child, inherited),
            &mut lines,
            &mut pending,
        );
    }
    lines.into_iter().fold(0.0, f32::max)
}

fn append_width(
    node: &HtmlDocumentNode,
    style: &CssStyle,
    lines: &mut Vec<f32>,
    pending: &mut Option<f32>,
) {
    if style.display == taffy::style::Display::None {
        return;
    }
    match node {
        HtmlDocumentNode::Text(text) => {
            let has_items = lines.last().is_some_and(|w| *w > 0.0);
            if text.starts_with(is_css_whitespace) {
                remember_pending_space(pending, has_items, || text_width(" ", style));
            }
            if !text.chars().all(is_css_whitespace) {
                advance_space(lines, pending);
                append_text(text, style, lines);
                if text.ends_with(is_css_whitespace) {
                    remember_pending_space(pending, true, || text_width(" ", style));
                }
            }
        }
        HtmlDocumentNode::Element { tag, .. } if tag == "br" => {
            *pending = None;
            lines.push(0.0);
        }
        HtmlDocumentNode::Element { .. }
            if style.white_space != CssWhiteSpace::NoWrap || style.inline_atomic =>
        {
            advance_space(lines, pending);
            append_element(node, style, lines);
        }
        HtmlDocumentNode::Element { children, .. } => {
            let first_line = lines.len() - 1;
            for child in children {
                append_width(
                    child,
                    &inline_metrics::child_style(child, style),
                    lines,
                    pending,
                );
            }
            let outer = style.intrinsic_outer_width(0.0);
            for line in &mut lines[first_line..] {
                *line += outer;
            }
        }
    }
}

fn advance_space(lines: &mut [f32], pending: &mut Option<f32>) {
    if let Some(line) = lines.last_mut() {
        *line += take_pending_space(pending).unwrap_or(0.0);
    }
}

fn append_text(text: &str, style: &CssStyle, lines: &mut [f32]) {
    if let Some(line) = lines.last_mut() {
        *line += inline_metrics::table_no_wrap_text_width(text, style);
    }
}

fn append_element(node: &HtmlDocumentNode, style: &CssStyle, lines: &mut [f32]) {
    if let Some(line) = lines.last_mut() {
        *line += TableIntrinsic::min_content_width(node, style);
    }
}

#[cfg(test)]
mod tests {
    use super::{append_element, append_text, min_content_width};
    use crate::renderer::backends::html_document::HtmlDocumentNode;
    use crate::renderer::backends::html_interactive::style::{CssStyle, CssWhiteSpace};

    #[test]
    fn nowrap_text_contributes_to_the_current_intrinsic_line() {
        let mut style = CssStyle::browser_default();
        style.white_space = CssWhiteSpace::NoWrap;
        let text = HtmlDocumentNode::Text("wide text".to_owned());

        assert!(min_content_width(&[text], &style) > 0.0);
    }

    #[test]
    fn empty_line_buffer_ignores_intrinsic_contributions() {
        let style = CssStyle::browser_default();
        let node = HtmlDocumentNode::Text("text".to_owned());
        let mut lines = [];
        let mut pending = Some(3.0);
        super::advance_space(&mut lines, &mut pending);
        assert_eq!(pending, Some(3.0));
        append_text("text", &style, &mut lines);
        append_element(&node, &style, &mut lines);
        assert!(lines.is_empty());
    }

    #[test]
    fn nowrap_nested_element_contributes_as_one_atomic_intrinsic_run() {
        let mut style = CssStyle::browser_default();
        style.white_space = CssWhiteSpace::NoWrap;
        let nested = HtmlDocumentNode::Element {
            node_id: 1,
            tag: "span".to_owned(),
            attributes: vec![("style".to_owned(), "display:inline-flex".to_owned())],
            children: vec![HtmlDocumentNode::Text("nested".to_owned())],
        };
        let width = min_content_width(std::slice::from_ref(&nested), &style);
        let text_width = min_content_width(&[HtmlDocumentNode::Text("nested".to_owned())], &style);

        assert!(width >= text_width);
    }

    #[test]
    fn display_none_child_is_ignored_while_adjacent_space_is_consumed() {
        let mut style = CssStyle::browser_default();
        style.white_space = CssWhiteSpace::NoWrap;
        let hidden = HtmlDocumentNode::Element {
            node_id: 5,
            tag: "span".to_owned(),
            attributes: vec![("style".to_owned(), "display:none".to_owned())],
            children: vec![HtmlDocumentNode::Text("hidden".to_owned())],
        };
        let width = min_content_width(
            &[
                HtmlDocumentNode::Text("visible ".to_owned()),
                hidden,
                HtmlDocumentNode::Text("text".to_owned()),
            ],
            &style,
        );
        let without_hidden = min_content_width(
            &[
                HtmlDocumentNode::Text("visible ".to_owned()),
                HtmlDocumentNode::Text("text".to_owned()),
            ],
            &style,
        );

        assert_eq!(width, without_hidden);
        assert!(width > 0.0);
    }
}
