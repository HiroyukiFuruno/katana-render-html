use super::super::html_document::HtmlDocumentNode;
use super::constants::{BUTTON_UA_BORDER_WIDTH, BUTTON_UA_HORIZONTAL_PADDING};
use super::document::{attribute, node_text};
use super::style::{CssBorderStyle, CssOutline, CssStyle};
use super::text_metrics::text_width;
use crate::markdown::svg_rasterize::SvgRasterizeOps;

const UA_CONTROL_FONT_SIZE: f32 = 13.3333;
const UA_CONTROL_LINE_HEIGHT: f32 = 15.3333;

pub(super) fn ua_control_style(style: &CssStyle) -> CssStyle {
    let mut style = style.clone();
    apply_control_typography(&mut style, SvgRasterizeOps::html_control_arial_family());
    style
}

fn apply_control_typography(style: &mut CssStyle, family: &str) {
    if style.explicit_typography {
        if !style
            .font_family
            .trim_matches(['\'', '"'])
            .eq_ignore_ascii_case("Arial")
        {
            return;
        }
    } else {
        style.font_size = UA_CONTROL_FONT_SIZE;
        style.line_height = UA_CONTROL_LINE_HEIGHT;
        style.line_height_factor = None;
        style.normal_line_height = false;
    }
    if !style.explicit_typography || family != "Arial" {
        style.set_font_family(family.to_string());
    }
    if family == "Arial" {
        style.localize_control_arial();
    }
}

pub(super) fn button_width(children: &[HtmlDocumentNode], width: f32, style: &CssStyle) -> f32 {
    if style.explicit_width {
        return style.explicit_width(width).unwrap_or(width);
    }
    (text_width(&node_text(children), style)
        + style.padding_left
        + style.padding_right
        + style.border_left_width()
        + style.border_right_width())
    .min(width)
}

pub(super) fn button_style(style: &CssStyle) -> CssStyle {
    let mut style = ua_control_style(style);
    if !style.explicit_background {
        style.background = Some("#efefef".to_string());
    }
    let has_author_border = style.explicit_border;
    style.border = Some(
        style
            .border
            .clone()
            .unwrap_or_else(|| "#6c757d".to_string()),
    );
    if !has_author_border {
        style.border_style = CssBorderStyle::Solid;
        style.border_width = BUTTON_UA_BORDER_WIDTH;
    }
    if !style.explicit_padding {
        style.padding_left = BUTTON_UA_HORIZONTAL_PADDING;
        style.padding_right = BUTTON_UA_HORIZONTAL_PADDING;
    }
    style
}

#[path = "control_style_select.rs"]
mod select;
pub(super) use select::{
    apply_disabled_select_color, apply_disabled_select_opacity, select_style,
    select_uses_native_arrow,
};
#[cfg(test)]
#[path = "control_style_select_tests.rs"]
mod select_tests;

pub(super) fn input_style(style: &CssStyle, focused: bool) -> CssStyle {
    let mut style = style.clone();
    apply_input_focus_outline(&mut style, focused);
    style.background = Some(
        style
            .background
            .clone()
            .unwrap_or_else(|| "#ffffff".to_string()),
    );
    if focused && style.outline.is_none() && !style.explicit_border {
        style.border = Some("#0969da".to_string());
    } else if style.border.is_none() {
        style.border = Some("#767676".to_string());
    }
    if !style.explicit_border {
        style.border_style = CssBorderStyle::Solid;
    }
    if style.border_width == 0.0 {
        style.border_width = 2.0;
    }
    style
}

fn apply_input_focus_outline(style: &mut CssStyle, focused: bool) {
    if focused && style.input_author_frame_override && style.outline.is_none() {
        style.outline = Some(CssOutline {
            width: 1.0,
            style: CssBorderStyle::Solid,
            style_explicit: true,
            color: Some("#005fcc".to_string()),
            color_explicit: true,
        });
    }
    if focused
        && let Some(outline) = &mut style.outline
        && !outline.style_explicit
    {
        outline.style = CssBorderStyle::Solid;
        if !outline.color_explicit {
            outline.color = Some("#0969da".to_string());
        }
    }
}

pub(super) fn visible_details_children(
    attributes: &[(String, String)],
    children: &[HtmlDocumentNode],
) -> Vec<HtmlDocumentNode> {
    let open = details_is_open(attributes);
    children
        .iter()
        .filter(|child| is_summary(child) || open)
        .cloned()
        .collect()
}

pub(super) fn details_is_open(attributes: &[(String, String)]) -> bool {
    attribute(attributes, "open").is_some()
}

pub(super) fn summary_height(style: &CssStyle) -> f32 {
    (style.height.unwrap_or(style.line_height) + style.padding_top + style.padding_bottom)
        .max(style.min_height)
}

fn is_summary(node: &&HtmlDocumentNode) -> bool {
    matches!(node, HtmlDocumentNode::Element { tag, .. } if tag == "summary")
}

#[cfg(test)]
#[path = "control_style_form_tests.rs"]
mod tests;

#[cfg(test)]
#[path = "control_style_select_defaults_tests.rs"]
mod select_defaults_tests;

#[cfg(all(test, target_os = "macos"))]
#[path = "control_style_font_tests.rs"]
mod font_tests;
