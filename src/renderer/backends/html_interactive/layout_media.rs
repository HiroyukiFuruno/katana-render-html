use super::constants::MIN_LAYOUT_WIDTH;
use super::document::attribute;
use super::layout::HtmlLayoutRenderer;
use super::style::CssStyle;
use super::svg::{escape_xml, snap_paint_coordinate};
use super::types::{ElementRenderContext, LayoutContext};
use crate::markdown::svg_rasterize::SvgRasterizeOps;
use crate::renderer::backends::html_document::{
    EMBEDDED_SVG_HEIGHT_PLACEHOLDER, EMBEDDED_SVG_MARKUP_ATTRIBUTE, EMBEDDED_SVG_WIDTH_PLACEHOLDER,
    EMBEDDED_SVG_X_PLACEHOLDER, EMBEDDED_SVG_Y_PLACEHOLDER,
};

#[path = "layout_media_png.rs"]
mod png;
#[path = "layout_media_raster.rs"]
mod raster;
use raster::image_box_size;
pub(super) use raster::inline_image_dimensions;

#[path = "layout_media_svg_size.rs"]
mod svg_size;

use svg_size::{embedded_svg_size, intrinsic_svg_width};
#[cfg(test)]
use svg_size::{parse_svg_length, parse_view_box};

const DEFAULT_IMAGE_MAX_HEIGHT: f32 = 240.0;

impl HtmlLayoutRenderer {
    pub(super) fn render_image(
        &mut self,
        element: ElementRenderContext<'_>,
        layout: LayoutContext<'_>,
    ) -> f32 {
        let style = layout.style;
        let start = layout.y + style.margin_top;
        let left = layout.x + style.margin_left;
        let available_width = layout.width.max(MIN_LAYOUT_WIDTH);
        let Some(source) = attribute(element.attributes, "src") else {
            return start + style.margin_bottom;
        };
        let geometry = raster::image_geometry(source, available_width, style);
        let (image_width, image_height) = geometry.size;
        // 仮の寸法しかないときは描画先に合わせて画像を引き伸ばさない。
        let aspect = if geometry.has_natural_size {
            "none"
        } else {
            "xMidYMid meet"
        };
        // 割合の基準幅を画像幅として記録しない。スクロールは描画座標だけに反映する。
        self.record_leaf_box_geometry(element.node_id, left, start, image_width, image_height);
        let x = left - self.scroll_x;
        let image_y = start - self.scroll_y;
        self.svg.push_str(&format!(
            r#"<image href="{}" x="{x}" y="{image_y}" width="{image_width}" height="{image_height}" preserveAspectRatio="{aspect}"/>"#,
            escape_xml(source)
        ));
        start + image_height + style.margin_bottom
    }

    pub(super) fn render_embedded_svg(
        &mut self,
        attributes: &[(String, String)],
        layout: LayoutContext<'_>,
    ) -> f32 {
        let start = layout.y + layout.style.margin_top;
        let available_width = (layout.width - layout.style.margin_left - layout.style.margin_right)
            .max(MIN_LAYOUT_WIDTH);
        let Some(markup) = attribute(attributes, EMBEDDED_SVG_MARKUP_ATTRIBUTE) else {
            return start + layout.style.margin_bottom;
        };
        let (svg_width, svg_height) = embedded_svg_size(attributes, available_width, layout.style);
        /* WHY: 自然寸法と幅制約を適用したSVGの実幅からauto marginを解決する。 */
        /* WHY: 原点の小数差は未解決のため、既存pixel snap契約を維持し、寸法量子化とは分離する。 */
        let x = snap_paint_coordinate(embedded_svg_x(
            layout.x,
            available_width,
            svg_width,
            layout.style,
        )) - self.scroll_x;
        let y = snap_paint_coordinate(start) - self.scroll_y;
        let positioned = position_embedded_svg(markup, x, y, svg_width, svg_height);
        let svg = inherit_svg_text_style(&positioned, layout.style);
        self.svg.push_str(&svg);
        start + svg_height + layout.style.margin_bottom
    }
}

fn embedded_svg_x(x: f32, available_width: f32, svg_width: f32, style: &CssStyle) -> f32 {
    let auto_margin_count =
        usize::from(style.margin_left_auto) + usize::from(style.margin_right_auto);
    let remaining_width = (available_width - svg_width).max(0.0);
    let auto_left = if style.margin_left_auto {
        remaining_width / auto_margin_count as f32
    } else {
        0.0
    };
    x + style.margin_left + auto_left
}

pub(super) fn intrinsic_image_width(
    node: &crate::renderer::backends::html_document::HtmlDocumentNode,
    available_width: f32,
    style: &CssStyle,
) -> Option<f32> {
    let crate::renderer::backends::html_document::HtmlDocumentNode::Element {
        tag, attributes, ..
    } = node
    else {
        return None;
    };
    match tag.as_str() {
        "img" => attribute(attributes, "src")
            .map(|source| image_box_size(source, available_width, style).0),
        "svg" => intrinsic_svg_width(attributes, available_width, style),
        _ => None,
    }
}

pub(super) fn resolved_svg_width(
    node: &crate::renderer::backends::html_document::HtmlDocumentNode,
    available_width: f32,
    style: &CssStyle,
) -> Option<f32> {
    let crate::renderer::backends::html_document::HtmlDocumentNode::Element {
        tag, attributes, ..
    } = node
    else {
        return None;
    };
    (tag == "svg").then(|| embedded_svg_size(attributes, available_width, style).0)
}

fn position_embedded_svg(markup: &str, x: f32, y: f32, width: f32, height: f32) -> String {
    markup
        .replace(EMBEDDED_SVG_X_PLACEHOLDER, &x.to_string())
        .replace(EMBEDDED_SVG_Y_PLACEHOLDER, &y.to_string())
        .replace(EMBEDDED_SVG_WIDTH_PLACEHOLDER, &width.to_string())
        .replace(EMBEDDED_SVG_HEIGHT_PLACEHOLDER, &height.to_string())
}

fn inherit_svg_text_style(markup: &str, style: &CssStyle) -> String {
    let family = escape_xml(style.used_font_family());
    let color = escape_xml(&style.color);
    let size = SvgRasterizeOps::effective_html_font_size(style.font_size);
    let font_style = if style.italic { "italic" } else { "normal" };
    /* WHY: HTML文字用の空白保持を埋め込みSVGへ漏らさず、内部の明示指定を優先させる。 */
    format!(
        r#"<g xml:space="default" color="{color}" font-family="{family}" font-size="{size}" font-weight="{}" font-style="{font_style}">{markup}</g>"#,
        style.font_weight
    )
}

#[cfg(test)]
#[path = "layout_media_tests.rs"]
mod tests;

#[cfg(test)]
#[path = "layout_media_svg_intrinsic_tests.rs"]
mod svg_intrinsic_tests;

#[cfg(test)]
#[path = "layout_media_svg_origin_tests.rs"]
mod svg_origin_tests;

#[cfg(test)]
#[path = "layout_media_svg_whitespace_tests.rs"]
mod svg_whitespace_tests;

#[cfg(test)]
#[path = "layout_media_svg_current_color_tests.rs"]
mod svg_current_color_tests;

#[cfg(test)]
#[path = "layout_media_test_support.rs"]
mod test_support;

#[cfg(test)]
#[path = "layout_media_vertical_tests.rs"]
mod vertical_tests;

#[cfg(test)]
#[path = "layout_media_positioned_tests.rs"]
mod positioned_tests;

#[cfg(test)]
#[path = "layout_media_image_line_tests.rs"]
mod image_line_tests;

#[cfg(test)]
#[path = "layout_media_image_geometry_tests.rs"]
mod image_geometry_tests;
