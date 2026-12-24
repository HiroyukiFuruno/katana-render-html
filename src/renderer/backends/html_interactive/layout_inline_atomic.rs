use super::super::super::html_document::HtmlDocumentNode;
use super::super::constants::{INPUT_HEIGHT, LAYOUT_FLOAT_EPSILON};
use super::super::layout::HtmlLayoutRenderer;
use super::super::style::CssStyle;
use super::super::types::{DetailsContext, LayoutContext};
use super::render::whitespace::advance_pending_inline_space;
use super::state::InlineFlowState;

impl HtmlLayoutRenderer {
    pub(super) fn render_inline_node(
        &mut self,
        node: &HtmlDocumentNode,
        inline_width: f32,
        containing_inline_size: f32,
        inherited: &CssStyle,
        details: DetailsContext,
        inline: &mut InlineFlowState,
    ) {
        let input = input_style(node, inherited);
        let is_inline_image = matches!(
            node,
            HtmlDocumentNode::Element { tag, .. } if tag == "img"
        );
        // 静的位置だけを渡し、保留中の空白や通常の行の幅・高さは消費しない。
        if input.as_ref().is_some_and(CssStyle::is_out_of_flow)
            || super::InlineMeasurement::is_positioned_image(node, inherited)
        {
            self.render_node(
                node,
                inline.cursor_x,
                inline.y,
                containing_inline_size,
                inherited,
                details,
            );
            return;
        }
        advance_pending_inline_space(inline, inherited);
        prepare_atomic_line(inline, inline_width);
        let element_box_start = self.element_boxes.len();
        let origin_x = inline.cursor_x + inline.mixed_line_offset(0);
        let atomic_y = atomic_line_y(node, inherited, inline, input.as_ref());
        // 画像の描画側は元の包含幅から割合指定を解決する。確定した画像幅を再度掛けない。
        let layout_width = if is_inline_image {
            containing_inline_size
        } else {
            inline_width
        };
        inline.bottom = inline
            .bottom
            .max(self.render_node_with_percentage_padding_inline_size(
                node,
                LayoutContext::new(origin_x, atomic_y, layout_width, inherited, details),
                containing_inline_size,
            ));
        // 画像の下端は基準線なので、画像だけの行でも基準線の下にある領域を確保する。
        if is_inline_image {
            inline.bottom = inline
                .bottom
                .max(inline.y + inline.line_advance(1, inherited));
        }
        let image_right = is_inline_image.then_some(origin_x + inline_width);
        self.record_inline_atomic_fragment(element_box_start, image_right);
        inline.cursor_x += inline_width;
        inline.has_items = true;
    }

    fn record_inline_atomic_fragment(
        &mut self,
        element_box_start: usize,
        image_right: Option<f32>,
    ) {
        let Some(element_box) = self.element_boxes.get(element_box_start) else {
            return;
        };
        if !element_box.participates_in_flow || !element_box.inline_fragments.is_empty() {
            return;
        }
        let (x, y, width, height) = (
            element_box.x,
            element_box.y,
            element_box.width,
            element_box.height,
        );
        self.record_inline_fragment(x, y, width, height);
        // 親の範囲は右余白まで含む。画像の切り取りに使う矩形は広げない。
        if let Some(right) = image_right
            && right > x + width + LAYOUT_FLOAT_EPSILON
        {
            self.record_inline_fragment(right, y, 0.0, height);
        }
    }
}

fn prepare_atomic_line(inline: &mut InlineFlowState, width: f32) {
    if inline.has_items && inline.cursor_x + width > inline.x + inline.width + LAYOUT_FLOAT_EPSILON
    {
        inline.y = inline.bottom;
        inline.cursor_x = inline.x;
        inline.bottom = inline.y;
        inline.advance_line_index(1);
    }
}

fn atomic_line_y(
    node: &HtmlDocumentNode,
    inherited: &CssStyle,
    inline: &InlineFlowState,
    input: Option<&CssStyle>,
) -> f32 {
    if let Some(metrics) = super::atomic_metrics::inline_box_metrics(node, inherited, inline.width)
    {
        let baseline = inline
            .text_line_style(0, inherited)
            .text_baseline_offset
            .unwrap_or(metrics.baseline);
        return inline.y + (baseline - metrics.baseline).max(0.0);
    }
    input.map_or(inline.y, |style| {
        inline.y + (inherited.line_height - replaced_control_height(style)).max(0.0)
    })
}

fn input_style(node: &HtmlDocumentNode, inherited: &CssStyle) -> Option<CssStyle> {
    let HtmlDocumentNode::Element {
        tag, attributes, ..
    } = node
    else {
        return None;
    };
    if tag != "input" {
        return None;
    }
    Some(CssStyle::from_element(tag, attributes, inherited))
}

fn replaced_control_height(style: &CssStyle) -> f32 {
    style
        .height
        .map(|height| style.outer_height(height))
        .unwrap_or(INPUT_HEIGHT)
        .max(style.minimum_outer_height())
}

#[cfg(test)]
mod tests {
    use super::{CssStyle, HtmlDocumentNode, replaced_control_height};

    #[test]
    fn input_replaced_control_uses_its_outer_height_for_baseline_alignment() {
        let node = HtmlDocumentNode::Element {
            node_id: 1,
            tag: "input".to_string(),
            attributes: Vec::new(),
            children: Vec::new(),
        };
        assert_eq!(
            super::input_style(&node, &CssStyle::browser_default())
                .as_ref()
                .map(replaced_control_height),
            Some(21.0)
        );
    }
}
