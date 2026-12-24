use crate::renderer::backends::html_document::HtmlDocumentNode;
use crate::renderer::backends::html_interactive::document::attribute;
use crate::renderer::backends::html_interactive::layout::HtmlLayoutRenderer;
use crate::renderer::backends::html_interactive::style::CssStyle;

pub(super) fn can_plan_children(
    nodes: &[HtmlDocumentNode],
    style: &CssStyle,
    renderer: &HtmlLayoutRenderer,
    allow_boxes: bool,
) -> bool {
    nodes.iter().all(|node| match node {
        HtmlDocumentNode::Text(_) => true,
        HtmlDocumentNode::Element { tag, .. } if tag == "br" => true,
        HtmlDocumentNode::Element {
            node_id,
            tag,
            attributes,
            children,
        } => supported_child(
            *node_id,
            tag,
            attributes,
            children,
            style,
            renderer,
            allow_boxes,
        ),
    })
}

fn supported_child(
    node_id: u64,
    tag: &str,
    attributes: &[(String, String)],
    children: &[HtmlDocumentNode],
    parent: &CssStyle,
    renderer: &HtmlLayoutRenderer,
    allow_boxes: bool,
) -> bool {
    let child = CssStyle::from_element(tag, attributes, parent);
    if child.display == taffy::style::Display::None {
        return true;
    }
    // 文字の縦組み処理は画像を描画しないため、入れ子でも通常の描画経路に渡す。
    let safe = !child.inline_atomic
        && !matches!(tag, "a" | "label" | "img")
        && !renderer.clickable_nodes.contains(&node_id)
        && attribute(attributes, "onclick").is_none()
        && child.text_flow.writing_mode == parent.text_flow.writing_mode;
    let block = supported_block(tag)
        && (child.can_share_vertical_columns() || (allow_boxes && child.has_plain_static_box()));
    safe && (block || child.inline_block) && can_plan_children(children, &child, renderer, false)
}

fn supported_block(tag: &str) -> bool {
    matches!(tag, "p" | "h1" | "h2" | "h3" | "h4" | "h5" | "h6")
}
