use super::super::html_document::HtmlDocumentNode;
use super::document::{attribute, node_text};
use super::layout::HtmlLayoutRenderer;
use super::style::CssStyle;
use super::text_metrics::text_width;
use super::types::{ControlLayout, ElementRenderContext, HitTarget, HitTargetKind};
use taffy::style::{AlignContentKeyword, AlignItemsKeyword, Display, FlexDirection};

#[derive(Clone, Copy)]
struct ControlTextLayout {
    x: f32,
    width: f32,
    y: f32,
    height: f32,
}

impl HtmlLayoutRenderer {
    pub(super) fn paint_button(
        &mut self,
        element: ElementRenderContext<'_>,
        layout: ControlLayout<'_>,
    ) {
        let mut frame;
        let paint_style = if self
            .input_author_frame_sources
            .contains_key(&element.node_id)
            || layout.style.appearance_none
            || layout.style.background.as_deref() != Some("#efefef")
            || layout.style.border.as_deref() != Some("#767676")
        {
            layout.style
        } else {
            // 標準ボタンは寸法計算に両端2pxを使い、外周の1pxだけを塗る。
            frame = layout.style.clone();
            frame.border_width = 1.0;
            // 無効時は標準の枠と面だけを淡くする。文字色と透明度はカスケードの結果を保つ。
            if attribute(element.attributes, "disabled").is_some() {
                frame.background = Some("#eeeeee".to_owned());
                frame.border = Some("#d0d0d0".to_owned());
            }
            &frame
        };
        self.paint_box(layout.x, layout.y, layout.width, layout.height, paint_style);
        self.paint_button_text(element.children, layout);
        self.push_target(
            element.node_id,
            layout.x,
            layout.y,
            layout.width,
            layout.height,
            HitTargetKind::Click,
        );
    }

    fn paint_button_text(&mut self, children: &[HtmlDocumentNode], layout: ControlLayout<'_>) {
        let text = node_text(children);
        let text_layout = button_text_layout(&text, layout);
        self.paint_control_text(
            &text,
            text_layout.x,
            text_layout.width,
            text_layout.y,
            text_layout.height,
            layout.style,
        );
    }

    pub(super) fn paint_control_text(
        &mut self,
        text: &str,
        x: f32,
        width: f32,
        start: f32,
        height: f32,
        style: &CssStyle,
    ) {
        let baseline = start + (height - style.line_height) / 2.0 + style.font_size;
        self.paint_text_lines(&[text.to_string()], x, width, baseline, style);
    }

    pub(super) fn push_target(
        &mut self,
        node_id: u64,
        x: f32,
        y: f32,
        width: f32,
        height: f32,
        kind: HitTargetKind,
    ) {
        self.hit_targets.push(HitTarget {
            node_id,
            x,
            y,
            width,
            height,
            kind,
        });
    }
}

fn button_text_layout(text: &str, layout: ControlLayout<'_>) -> ControlTextLayout {
    let mut text_layout = ControlTextLayout {
        x: layout.x + layout.style.border_left_width() + layout.style.padding_left,
        width: layout.style.content_width(layout.width),
        y: layout.y,
        height: layout.height,
    };
    let Some((horizontal_centered, vertical_centered)) = flex_center_axes(layout.style) else {
        return text_layout;
    };

    // 匿名のフレックス項目の幅を文字幅に限定し、ボタン既定の中央揃えが再び効くのを防ぐ。
    let measured_width = text_width(text, layout.style).min(text_layout.width);
    if horizontal_centered {
        text_layout.x += (text_layout.width - measured_width) / 2.0;
    }
    text_layout.width = measured_width;
    text_layout.y = layout.y + layout.style.border_top_width() + layout.style.padding_top;
    text_layout.height = if vertical_centered {
        layout.style.content_height(layout.height)
    } else {
        layout.style.line_height
    };
    text_layout
}

fn flex_center_axes(style: &CssStyle) -> Option<(bool, bool)> {
    (style.display == Display::Flex).then(|| {
        let row_axis = matches!(
            style.flex_direction,
            FlexDirection::Row | FlexDirection::RowReverse
        );
        /* WHY: 従来の安全指定による配置を変えないため、既定と unsafe の中心位置だけを同じ軸へ投影する。 */
        let main_centered = style.justify_content.is_some_and(|alignment| {
            !alignment.is_safe() && alignment.keyword() == AlignContentKeyword::Center
        });
        let cross_centered = style.align_items.is_some_and(|alignment| {
            !alignment.is_safe() && alignment.keyword() == AlignItemsKeyword::Center
        });
        if row_axis {
            (main_centered, cross_centered)
        } else {
            (cross_centered, main_centered)
        }
    })
}

#[cfg(test)]
#[path = "layout_disabled_button_tests.rs"]
mod disabled_tests;
#[cfg(test)]
#[path = "layout_control_paint_tests.rs"]
mod tests;
