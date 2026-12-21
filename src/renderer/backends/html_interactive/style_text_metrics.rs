use super::super::constants::{
    CSS_LAYOUT_SUBPIXEL_SCALE, INPUT_HEIGHT, MONOSPACE_CHARACTER_WIDTH_FACTOR,
    TEXT_CHARACTER_WIDTH_FACTOR,
};
use super::{CssPosition, CssStyle};

impl CssStyle {
    pub(in super::super) fn differs_in_inline_metrics(&self, other: &Self) -> bool {
        self.font_size != other.font_size
            || self.line_height != other.line_height
            || self.line_height_factor != other.line_height_factor
            || self.used_font_family() != other.used_font_family()
            || self.font_weight != other.font_weight
            || self.italic != other.italic
            || self.letter_spacing != other.letter_spacing
            || self.text_spacing_trim != other.text_spacing_trim
    }

    pub(in super::super) fn is_plain_inherited_inline(&self, inherited: &Self) -> bool {
        !self.inline_atomic && plain_inline_box(self) && !self.differs_in_inline_metrics(inherited)
    }

    pub(in super::super) fn has_inline_metric_change(
        &self,
        children: &[super::super::super::html_document::HtmlDocumentNode],
    ) -> bool {
        children.iter().any(|child| {
            let super::super::super::html_document::HtmlDocumentNode::Element {
                tag,
                attributes,
                children,
                ..
            } = child
            else {
                return false;
            };
            let style = Self::from_element(tag, attributes, self);
            style.differs_in_inline_metrics(self) || style.has_inline_metric_change(children)
        })
    }

    pub(in crate::renderer::backends::html_interactive) fn text_character_width_factor(
        &self,
    ) -> f32 {
        if self
            .used_font_family()
            .to_ascii_lowercase()
            .contains("mono")
        {
            MONOSPACE_CHARACTER_WIDTH_FACTOR
        } else {
            TEXT_CHARACTER_WIDTH_FACTOR
        }
    }

    pub(in super::super) fn resolve_text_line_height(
        &mut self,
        children: &[super::super::super::html_document::HtmlDocumentNode],
    ) {
        self.resolve_text_line_height_for_children(children, false);
    }

    pub(in super::super) fn resolve_text_line_height_for_children(
        &mut self,
        children: &[super::super::super::html_document::HtmlDocumentNode],
        has_inline_text_control: bool,
    ) {
        if !self.normal_line_height {
            self.line_height = self.used_explicit_line_height();
            return;
        }
        let text = super::super::document::node_text(children);
        let measured = self
            .line_metrics(&text)
            .map_or(self.line_height, |(ascent, descent)| {
                (ascent + descent).round()
            });
        /* WHY: 入力欄の編集行は内部で配置し、親の行高は入力の有無にかかわらず周囲の文字から求める。 */
        let base = if has_inline_text_control {
            measured
        } else {
            self.line_height
        };
        self.line_height = Self::inline_line_box_height(children, self, base).unwrap_or(measured);
    }

    fn inline_line_box_height(
        children: &[super::super::super::html_document::HtmlDocumentNode],
        inherited: &Self,
        base: f32,
    ) -> Option<f32> {
        let mut line_height = base;
        let mut has_inline_item = false;
        for child in children {
            if let Some(item_height) = Self::inline_item_height(child, inherited) {
                has_inline_item = true;
                line_height = line_height.max(item_height);
            }
        }
        has_inline_item.then_some(line_height)
    }

    fn inline_item_height(
        child: &super::super::super::html_document::HtmlDocumentNode,
        inherited: &Self,
    ) -> Option<f32> {
        let super::super::super::html_document::HtmlDocumentNode::Element {
            tag,
            attributes,
            children,
            ..
        } = child
        else {
            return None;
        };
        let control = Self::from_element(tag, attributes, inherited);
        if matches!(control.position, CssPosition::Absolute | CssPosition::Fixed)
            || !control.inline_block
            || control.display == taffy::style::Display::None
        {
            return None;
        }
        if tag != "input"
            && Self::inherits_plain_inline_metrics(&control, inherited)
            && !control.has_inline_metric_change(children)
        {
            return None;
        }
        Self::inline_element_height(tag, children, control)
    }

    fn inherits_plain_inline_metrics(control: &Self, inherited: &Self) -> bool {
        control.is_plain_inherited_inline(inherited)
    }

    fn inline_element_height(
        tag: &str,
        children: &[super::super::super::html_document::HtmlDocumentNode],
        control: Self,
    ) -> Option<f32> {
        if tag == "input" {
            return Some(Self::input_outer_height(&control));
        }
        let measured = control
            .line_metrics(&super::super::document::node_text(children))
            .map(|(ascent, descent)| (ascent + descent).round());
        Self::inline_line_box_height(children, &control, control.line_height)
            .map(|nested| nested.max(measured.unwrap_or(0.0)))
            .or(measured)
    }

    fn input_outer_height(style: &Self) -> f32 {
        style
            .height
            .map(|height| style.outer_height(height))
            .unwrap_or(INPUT_HEIGHT)
            .max(style.minimum_outer_height())
    }
    fn used_explicit_line_height(&self) -> f32 {
        match self.line_height_factor {
            Some(factor) => {
                /* WHY: 単位なし行高は使用font-sizeを量子化してから乗算する。px値とは丸め順が異なる。 */
                let used_size = (self.font_size * CSS_LAYOUT_SUBPIXEL_SCALE).round()
                    / CSS_LAYOUT_SUBPIXEL_SCALE;
                (used_size * factor * CSS_LAYOUT_SUBPIXEL_SCALE).floor() / CSS_LAYOUT_SUBPIXEL_SCALE
            }
            None => {
                (self.line_height * CSS_LAYOUT_SUBPIXEL_SCALE).round() / CSS_LAYOUT_SUBPIXEL_SCALE
            }
        }
    }
}

fn plain_inline_box(style: &CssStyle) -> bool {
    style.background.is_none()
        && style.box_shadow.is_none()
        && style.border_width == 0.0
        && style.border_top_width() == 0.0
        && style.border_right_width() == 0.0
        && style.border_bottom_width() == 0.0
        && style.border_left_width() == 0.0
        && style.padding_top == 0.0
        && style.padding_right == 0.0
        && style.padding_bottom == 0.0
        && style.padding_left == 0.0
}

#[cfg(test)]
#[path = "style_text_metrics_tests.rs"]
mod tests;
