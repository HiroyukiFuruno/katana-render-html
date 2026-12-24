use super::super::layout::HtmlLayoutRenderer;
use super::super::types::LayoutContext;
use super::{ColumnItem, CssStyle, HtmlDocumentNode, InlineEvent, VerticalInlinePlan};

#[cfg(test)]
#[path = "layout_vertical_inline_paint_tests.rs"]
mod tests;

impl VerticalInlinePlan {
    pub(in crate::renderer::backends::html_interactive) fn paint(
        &self,
        renderer: &mut HtmlLayoutRenderer,
        origin: (f32, f32),
        width: f32,
        layout: LayoutContext<'_>,
        nodes: &[HtmlDocumentNode],
    ) {
        let mode = layout.style.text_flow.writing_mode;
        let mut owners = Vec::new();
        for event in &self.events {
            match event {
                InlineEvent::ChildBox {
                    index,
                    item,
                    containing_width,
                    center_offset,
                } => {
                    let center = origin.0 + self.columns.column_center(*item, width, mode);
                    let x = center - *center_offset;
                    let (dx, dy) = layout.static_flow_offset;
                    let child = LayoutContext::new(
                        x,
                        origin.1,
                        *containing_width,
                        layout.style,
                        layout.details,
                    )
                    .with_static_flow_offset(dx, dy);
                    renderer.render_node_with_layout_context(&nodes[*index], child);
                }
                InlineEvent::Enter(node_id, style) => {
                    owners.push(renderer.begin_inline_paint(*node_id, style));
                }
                InlineEvent::Leave(node_id) => {
                    renderer.finish_inline_paint(owners.pop(), *node_id, origin);
                }
                InlineEvent::Text {
                    text,
                    style,
                    item,
                    sideways,
                } => {
                    let center = origin.0 + self.columns.column_center(*item, width, mode);
                    let top = origin.1 + item.inline_start;
                    paint_fragment(renderer, text, (center, top), style, *item, *sideways);
                }
            }
        }
    }
}

fn paint_fragment(
    renderer: &mut HtmlLayoutRenderer,
    text: &str,
    origin: (f32, f32),
    style: &CssStyle,
    item: ColumnItem,
    sideways: bool,
) {
    let (center, top) = origin;
    renderer.record_inline_fragment(
        center - style.line_height / 2.0,
        top,
        style.line_height,
        item.inline_size,
    );
    renderer.paint_vertical_text(text, center, top, style, sideways);
}
