use super::super::layout_vertical_inline::VerticalInlinePlan;
use super::super::style::{CssLength, CssWritingMode};
use super::helpers::{container_flow_bottom, container_geometry};
use super::{HtmlDocumentNode, HtmlLayoutRenderer, LayoutContext};
#[path = "layout_container_vertical_eligibility.rs"]
mod eligibility;

impl HtmlLayoutRenderer {
    pub(in crate::renderer::backends::html_interactive) fn render_container_with_list_markers(
        &mut self,
        children: &[HtmlDocumentNode],
        layout: LayoutContext<'_>,
        ordered_list: Option<bool>,
    ) -> f32 {
        if ordered_list.is_none()
            && let Some(bottom) = self.render_vertical_inline_container(children, layout)
        {
            return bottom;
        }
        self.render_flow_container(children, layout, ordered_list)
    }

    fn render_vertical_inline_container(
        &mut self,
        children: &[HtmlDocumentNode],
        layout: LayoutContext<'_>,
    ) -> Option<f32> {
        let style = layout.style;
        let mode = style.text_flow.writing_mode;
        if mode == CssWritingMode::HorizontalTb
            || !eligibility::can_plan_children(children, style, self, true)
        {
            return None;
        }
        let limit = self
            .vertical_child_inline_limit(layout)
            .or_else(|| layout.used_border_box.map(|used| used.content_height));
        let available_height = limit.unwrap_or(self.viewport_height);
        let width = layout.used_border_box.map_or_else(
            || container_geometry(layout.x, layout.y, layout.width, style).inner_width,
            |used| used.content_width,
        );
        let plan = VerticalInlinePlan::for_container(
            children,
            style,
            available_height,
            width,
            limit.is_some(),
        );
        let geometry = vertical_geometry(children, layout, &plan, self);
        Some(self.paint_vertical_container_plan(&plan, &geometry, layout, limit, children))
    }

    pub(super) fn render_container_children_with_vertical_scope(
        &mut self,
        children: &[HtmlDocumentNode],
        geometry: &super::ContainerGeometry,
        layout: LayoutContext<'_>,
        ordered_list: Option<bool>,
    ) -> f32 {
        let previous = self.vertical_inline_limit;
        self.vertical_inline_limit = self.vertical_child_inline_limit(layout);
        let bottom = self.render_container_children(
            children,
            geometry,
            layout.style,
            layout.details,
            ordered_list,
            layout.static_flow_offset,
        );
        self.vertical_inline_limit = previous;
        bottom
    }

    pub(super) fn vertical_child_inline_limit(&self, layout: LayoutContext<'_>) -> Option<f32> {
        let style = layout.style;
        if style.text_flow.writing_mode == CssWritingMode::HorizontalTb {
            return None;
        }
        let own = style.children_height().or_else(|| {
            style
                .max_height
                .map(|height| style.content_height(style.outer_height(height)))
        });
        let inherited = self
            .vertical_inline_limit
            .map(|height| style.content_height(height - style.margin_top - style.margin_bottom));
        match (own, inherited) {
            (Some(own), Some(parent)) => Some(own.min(parent)),
            (own, parent) => own.or(parent),
        }
    }

    fn paint_vertical_container_plan(
        &mut self,
        plan: &VerticalInlinePlan,
        geometry: &super::ContainerGeometry,
        layout: LayoutContext<'_>,
        limit: Option<f32>,
        children: &[HtmlDocumentNode],
    ) -> f32 {
        let style = layout.style;
        let box_start = self.svg.len();
        let descendant_box_start = self.element_boxes.len();
        let previous = self.vertical_inline_limit;
        self.vertical_inline_limit = limit;
        plan.paint(
            self,
            (geometry.inner_x, geometry.inner_y),
            geometry.inner_width,
            layout,
            children,
        );
        self.vertical_inline_limit = previous;
        // 縦書きの子ブロックの自動高さは親のインライン方向を満たす。
        // 文字の送りだけでクリップすると、最終字の下端を欠くことがある。
        let inline_size = if self.vertical_inline_limit.is_some()
            && !style.inline_block
            && style.height.is_none()
        {
            limit.unwrap_or(self.viewport_height)
        } else {
            plan.height()
        };
        let bottom = geometry.inner_y + inline_size;
        let height = self.container_height_for_layout(bottom, geometry, layout);
        self.finish_container_paint(box_start, descendant_box_start, geometry, height, style);
        self.record_vertical_container_box(geometry, height);
        container_flow_bottom(geometry, height, layout)
    }

    fn record_vertical_container_box(&mut self, geometry: &super::ContainerGeometry, height: f32) {
        if let Some(node_id) = self.current_element_owner() {
            self.record_leaf_box_geometry(
                node_id,
                geometry.box_x,
                geometry.start,
                geometry.box_width,
                height,
            );
        }
    }
}
fn vertical_geometry(
    children: &[HtmlDocumentNode],
    layout: LayoutContext<'_>,
    plan: &VerticalInlinePlan,
    renderer: &HtmlLayoutRenderer,
) -> super::ContainerGeometry {
    if layout.style.width.is_some() || layout.used_border_box.is_some() {
        return renderer.container_geometry_for_layout(children, layout);
    }
    let mut style = layout.style.clone();
    style.width = Some(CssLength::Px(plan.width()));
    style.box_sizing = super::super::style::CssBoxSizing::ContentBox;
    container_geometry(layout.x, layout.y, layout.width, &style)
}

#[cfg(test)]
mod tests {
    use super::{HtmlLayoutRenderer, LayoutContext};
    use crate::renderer::backends::html_browser::HtmlBrowserViewport;
    use crate::renderer::backends::html_interactive::style::CssStyle;
    use crate::renderer::backends::html_interactive::types::DetailsContext;
    use std::collections::HashMap;

    #[test]
    fn vertical_child_limit_is_bounded_by_the_active_parent_scope() {
        let viewport = HtmlBrowserViewport {
            width: 320,
            height: 240,
            device_scale_factor: 1.0,
        };
        let mut renderer = HtmlLayoutRenderer::new(viewport, 0.0, &HashMap::new(), None);
        renderer.vertical_inline_limit = Some(80.0);
        let style = CssStyle::from_element(
            "div",
            &[(
                "style".into(),
                "writing-mode:vertical-rl;height:120px".into(),
            )],
            &CssStyle::browser_default(),
        );
        let layout = LayoutContext::new(0.0, 0.0, 200.0, &style, DetailsContext::NONE);

        assert_eq!(renderer.vertical_child_inline_limit(layout), Some(80.0));
    }
}
