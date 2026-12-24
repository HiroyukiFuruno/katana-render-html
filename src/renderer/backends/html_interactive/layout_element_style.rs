use super::super::super::html_document::HtmlDocumentNode;
use super::super::document::attribute;
use super::super::style::{CssPosition, CssStyle};
use super::super::types::ElementRenderContext;
use super::HtmlLayoutRenderer;

impl HtmlLayoutRenderer {
    pub(in crate::renderer::backends::html_interactive) fn element_style(
        &self,
        element: ElementRenderContext<'_>,
        inherited: &CssStyle,
    ) -> CssStyle {
        let mut style = CssStyle::from_element(element.tag, element.attributes, inherited);
        if self.canvas_background_owner == Some(element.node_id) {
            style.background = None;
        }
        if element.tag.eq_ignore_ascii_case("input") {
            style.apply_input_frame_author_override(
                self.input_author_frame_sources
                    .get(&element.node_id)
                    .map(String::as_str),
            );
        }
        style.resolve_min_content_width(element.children);
        let inline_text_control = style.normal_line_height
            && element
                .children
                .iter()
                .any(|child| Self::is_inline_text_control(child, &style));
        style.resolve_text_line_height_for_children(element.children, inline_text_control);
        style
    }

    fn is_inline_text_control(child: &HtmlDocumentNode, inherited: &CssStyle) -> bool {
        let HtmlDocumentNode::Element {
            tag, attributes, ..
        } = child
        else {
            return false;
        };
        if tag != "input"
            || attribute(attributes, "type").is_some_and(|kind| !kind.eq_ignore_ascii_case("text"))
        {
            return false;
        }
        let control = CssStyle::from_element(tag, attributes, inherited);
        control.inline_block
            && control.display != taffy::style::Display::None
            && !matches!(control.position, CssPosition::Absolute | CssPosition::Fixed)
    }
}
