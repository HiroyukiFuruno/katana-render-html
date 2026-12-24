use super::super::layout::HtmlLayoutRenderer;
use super::super::layout_element::ElementPaintScope;
use super::super::style::{CssPosition, CssStyle};
use super::super::types::{ElementBox, InlineFragment};
use super::state::InlineFlowState;

pub(in crate::renderer::backends::html_interactive) struct InlinePaint<'a> {
    index: usize,
    clip: Option<(ElementPaintScope, &'a CssStyle)>,
}

impl HtmlLayoutRenderer {
    pub(in crate::renderer::backends::html_interactive) fn begin_inline_paint<'a>(
        &mut self,
        node_id: u64,
        style: &'a CssStyle,
    ) -> InlinePaint<'a> {
        // 行の途中でボックスを独立させると後続の文字が移動する。描画範囲だけを分ける。
        let clip = if style.inset_clip.is_some() && style.inline_block && !style.inline_atomic {
            Some((self.begin_element_paint_scope(node_id, style), style))
        } else {
            self.ownership.inline_fragment_owners.push(node_id);
            None
        };
        let index = self.start_element_box(
            node_id,
            self.in_flow_positioning_context(),
            true,
            self.positioning_origin_node_id(node_id, CssPosition::Static),
        );
        InlinePaint { index, clip }
    }

    pub(in crate::renderer::backends::html_interactive) fn finish_inline_paint(
        &mut self,
        paint: Option<InlinePaint<'_>>,
        node_id: u64,
        origin: (f32, f32),
    ) {
        if let Some(paint) = paint {
            self.finish_inline_fragment_box(paint.index, node_id, origin.0, origin.1);
            if let Some((scope, style)) = paint.clip {
                self.finish_element_paint_scope(scope, node_id, style);
                return;
            }
        }
        let owner = self.ownership.inline_fragment_owners.pop();
        debug_assert_eq!(owner, Some(node_id));
    }

    pub(super) fn finish_inline_flow_box(
        &mut self,
        paint: InlinePaint<'_>,
        node_id: u64,
        insertion: (f32, f32),
        inline: &mut InlineFlowState,
    ) {
        let element_box_index = paint.index;
        self.finish_inline_paint(Some(paint), node_id, insertion);
        if !inline.supports_run_alignment()
            && inline.y == insertion.1
            && let Some(element_box) = self.element_boxes.get(element_box_index)
        {
            inline.cursor_x = inline.cursor_x.max(element_box.x + element_box.width);
        }
    }

    fn finish_inline_fragment_box(
        &mut self,
        index: usize,
        node_id: u64,
        insertion_x: f32,
        insertion_y: f32,
    ) {
        let line_break_fragments = self.line_break_fragments(index, insertion_x);
        let static_flow_offset = self.current_static_flow_offset();
        let element_box = &mut self.element_boxes[index];
        debug_assert_eq!(element_box.node_id, node_id);
        element_box.inline_fragments.extend(line_break_fragments);
        set_inline_fragment_bounds(element_box, insertion_x, insertion_y);
        element_box.static_flow_offset = static_flow_offset;
    }

    fn line_break_fragments(&self, index: usize, insertion_x: f32) -> Vec<InlineFragment> {
        self.element_boxes[index + 1..]
            .iter()
            .filter(|element_box| is_in_flow_fragment(element_box))
            .map(|element_box| {
                InlineFragment::new(insertion_x, element_box.y, 0.0, element_box.height)
            })
            .collect()
    }

    pub(in crate::renderer::backends::html_interactive) fn record_inline_fragment(
        &mut self,
        x: f32,
        y: f32,
        width: f32,
        height: f32,
    ) {
        if width < 0.0 || height <= 0.0 {
            return;
        }
        for owner in &self.ownership.inline_fragment_owners {
            if let Some(&index) = self.ownership.element_box_indices.get(owner)
                && let Some(element_box) = self.element_boxes.get_mut(index)
            {
                element_box
                    .inline_fragments
                    .push(InlineFragment::new(x, y, width, height));
            }
        }
    }
}

fn is_in_flow_fragment(element_box: &ElementBox) -> bool {
    // 子の文字断片は既に各祖先へ登録済み。行頭の仮の断片で切り取り幅を広げない。
    element_box.inline_fragments.is_empty()
        && element_box.participates_in_flow
        && element_box.width > 0.0
        && element_box.height > 0.0
}

fn set_inline_fragment_bounds(element_box: &mut ElementBox, insertion_x: f32, insertion_y: f32) {
    let (x, y, width, height) = inline_fragment_bounds(&element_box.inline_fragments).unwrap_or((
        insertion_x,
        insertion_y,
        0.0,
        0.0,
    ));
    element_box.x = x;
    element_box.y = y;
    element_box.width = width;
    element_box.height = height;
    element_box.transformed_corners = ElementBox::rectangle_corners(x, y, width, height);
}

fn inline_fragment_bounds(fragments: &[InlineFragment]) -> Option<(f32, f32, f32, f32)> {
    let first = fragments.first()?;
    let (mut x, mut y, width, height) = first.transformed_axis_aligned();
    let (mut right, mut bottom) = (x + width, y + height);
    for fragment in fragments.iter().skip(1) {
        let (fragment_x, fragment_y, fragment_width, fragment_height) =
            fragment.transformed_axis_aligned();
        x = x.min(fragment_x);
        y = y.min(fragment_y);
        right = right.max(fragment_x + fragment_width);
        bottom = bottom.max(fragment_y + fragment_height);
    }
    Some((x, y, right - x, bottom - y))
}

#[cfg(test)]
mod tests {
    use super::super::super::layout::HtmlLayoutRenderer;
    use super::super::super::types::ElementPositioningContext;
    use crate::renderer::backends::html_browser::HtmlBrowserViewport;
    use std::collections::HashMap;

    #[test]
    fn record_inline_fragment_ignores_negative_width_and_zero_height() {
        let viewport = HtmlBrowserViewport {
            width: 320,
            height: 240,
            device_scale_factor: 1.0,
        };
        let mut renderer = HtmlLayoutRenderer::new(viewport, 0.0, &HashMap::new(), None);
        renderer.start_element_box(7, ElementPositioningContext::InFlow, true, None);
        renderer.ownership.inline_fragment_owners.push(7);

        renderer.record_inline_fragment(1.0, 2.0, -1.0, 3.0);
        renderer.record_inline_fragment(1.0, 2.0, 4.0, 0.0);

        assert!(renderer.element_boxes[0].inline_fragments.is_empty());
    }

    #[test]
    fn record_inline_fragment_ignores_owner_without_an_element_box() {
        let viewport = HtmlBrowserViewport {
            width: 320,
            height: 240,
            device_scale_factor: 1.0,
        };
        let mut renderer = HtmlLayoutRenderer::new(viewport, 0.0, &HashMap::new(), None);
        renderer.ownership.inline_fragment_owners.push(7);
        renderer.record_inline_fragment(1.0, 2.0, 4.0, 3.0);
        assert!(renderer.element_boxes.is_empty());
    }
}
