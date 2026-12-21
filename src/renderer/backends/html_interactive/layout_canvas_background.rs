use super::layout::HtmlLayoutRenderer;
use super::style::CssStyle;
use super::svg;

#[derive(Debug, PartialEq, Eq)]
pub(super) struct CanvasBackground {
    pub(super) root_node_id: u64,
    pub(super) owner_node_id: u64,
    pub(super) fill: String,
}

impl CanvasBackground {
    pub(super) fn prepare(
        self,
        renderer: &mut HtmlLayoutRenderer,
        root_style: &CssStyle,
    ) -> Option<Self> {
        renderer.canvas_background_owner = Some(self.owner_node_id);
        if self
            .fill
            .split_once('(')
            .is_some_and(|(name, _)| name.eq_ignore_ascii_case("linear-gradient"))
        {
            return Some(self);
        }
        let mut canvas = root_style.clone();
        canvas.background = Some(self.fill);
        renderer.svg.push_str(&svg::box_svg(
            renderer.next_gradient_id,
            0.0,
            0.0,
            renderer.viewport_width,
            renderer.viewport_height,
            &canvas,
        ));
        renderer.next_gradient_id += 1;
        renderer.document_paint_start = renderer.svg.len();
        None
    }

    pub(super) fn paint_gradient(self, renderer: &mut HtmlLayoutRenderer, mut canvas: CssStyle) {
        // CSS Backgrounds 3 §2.11。body から伝播しても配置基準は html の padding box。
        let Some(root) = renderer
            .ownership
            .element_box_indices
            .get(&self.root_node_id)
            .and_then(|index| renderer.element_boxes.get(*index))
        else {
            return;
        };
        let area = root.padding_edge;
        let width = renderer.viewport_width;
        let height = renderer.viewport_height;
        if !area.width.is_finite()
            || !area.height.is_finite()
            || area.width <= 0.0
            || area.height <= 0.0
        {
            return;
        }
        let x = TileAxis::new(area.x - renderer.scroll_x, area.width, width);
        let y = TileAxis::new(area.y - renderer.scroll_y, area.height, height);
        canvas.background = Some(self.fill);
        let mut paint = String::new();
        for left in x.origins() {
            for top in y.origins() {
                paint.push_str(&svg::box_svg(
                    renderer.next_gradient_id,
                    left,
                    top,
                    area.width,
                    area.height,
                    &canvas,
                ));
                renderer.next_gradient_id += 1;
            }
        }
        if x.repeat || y.repeat {
            paint = x.pattern(&y, &paint);
        }
        renderer
            .svg
            .insert_str(renderer.document_paint_start, &paint);
        renderer.document_paint_start += paint.len();
    }
}

// 短い軸は pattern で反復し、長い軸は画面に交差する最大2枚だけを描く。
// 文書全長にわたる中間画像と極小サイズでの大量な要素生成を避ける。
struct TileAxis {
    offset: f32,
    size: f32,
    viewport: f32,
    repeat: bool,
}

impl TileAxis {
    fn new(origin: f32, size: f32, viewport: f32) -> Self {
        Self {
            offset: -(-origin).rem_euclid(size),
            size,
            viewport,
            repeat: size < viewport,
        }
    }

    fn origins(&self) -> impl Iterator<Item = f32> {
        let start = if self.repeat { 0.0 } else { self.offset };
        let next = start + self.size;
        std::iter::once(start).chain((!self.repeat && next < self.viewport).then_some(next))
    }

    fn pattern(&self, vertical: &Self, paint: &str) -> String {
        let (width, height) = (self.viewport, vertical.viewport);
        let (x, w) = self.pattern_bounds();
        let (y, h) = vertical.pattern_bounds();
        format!(
            r#"<defs><pattern id="krr-canvas" patternUnits="userSpaceOnUse" x="{x}" y="{y}" width="{w}" height="{h}" viewBox="0 0 {w} {h}">{paint}</pattern></defs><rect width="{width}" height="{height}" fill="url(#krr-canvas)"/>"#
        )
    }

    fn pattern_bounds(&self) -> (f32, f32) {
        if self.repeat {
            (self.offset, self.size)
        } else {
            (0.0, self.viewport)
        }
    }
}

#[cfg(test)]
mod tests {
    use super::{CanvasBackground, CssStyle, HtmlLayoutRenderer};
    use crate::renderer::backends::html_browser::HtmlBrowserViewport;
    use std::collections::HashMap;

    #[test]
    fn missing_root_box_skips_gradient_paint_without_mutating_renderer() {
        let viewport = HtmlBrowserViewport {
            width: 320,
            height: 240,
            device_scale_factor: 1.0,
        };
        let mut renderer = HtmlLayoutRenderer::new(viewport, 0.0, &HashMap::new(), None);
        let before = renderer.svg.clone();
        let gradient_id = renderer.next_gradient_id;
        let background = CanvasBackground {
            root_node_id: 42,
            owner_node_id: 7,
            fill: "linear-gradient(red, blue)".to_owned(),
        };

        background.paint_gradient(&mut renderer, CssStyle::browser_default());

        assert_eq!(renderer.svg, before);
        assert_eq!(renderer.next_gradient_id, gradient_id);
    }
}
