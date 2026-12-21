use std::borrow::Cow;

#[path = "style_border_radius.rs"]
mod border_radius;
#[path = "style_box_eligibility.rs"]
mod box_eligibility;
#[path = "style_clear.rs"]
mod clear;
#[path = "style_columns_declaration.rs"]
mod columns_declaration;
#[path = "style_construction.rs"]
mod construction;
#[path = "style_declaration.rs"]
mod declaration;
#[path = "style_declaration_element.rs"]
mod declaration_element;
#[path = "style_dimension_declaration.rs"]
mod dimension_declaration;
#[path = "style_font_context.rs"]
mod font_context;
#[path = "style_formatting_context.rs"]
mod formatting_context;
#[path = "style_input_frame_author.rs"]
mod input_frame_author;
#[path = "style_legacy_attributes.rs"]
mod legacy_attributes;
#[path = "style_outline.rs"]
mod outline;
#[cfg(test)]
#[path = "style_property_case_tests.rs"]
mod property_case_tests;
#[path = "style_rotation.rs"]
mod rotation;
#[path = "style_select_background.rs"]
mod select_background;
#[path = "style_border_declaration.rs"]
mod style_border_declaration;
#[cfg(test)]
#[path = "style_border_inheritance_tests.rs"]
mod style_border_inheritance_tests;
#[path = "style_box.rs"]
mod style_box;
#[path = "style_box_declaration.rs"]
mod style_box_declaration;
#[path = "style_box_margin_resolution.rs"]
mod style_box_margin_resolution;
#[path = "style_box_padding_resolution.rs"]
mod style_box_padding_resolution;
#[path = "style_flex_declaration.rs"]
mod style_flex_declaration;
#[path = "style_shadow_declaration.rs"]
mod style_shadow_declaration;
#[path = "style_typography_declaration.rs"]
mod style_typography_declaration;
#[path = "style_taffy_bridge.rs"]
mod taffy_bridge;
#[path = "style_taffy_bridge_types.rs"]
mod taffy_bridge_types;
#[path = "style_taffy_bridge_values.rs"]
mod taffy_bridge_values;
#[path = "style_tag_defaults.rs"]
mod tag_defaults;
#[cfg(test)]
#[path = "style_text_defaults_tests.rs"]
mod text_defaults_tests;
#[path = "style_text_metrics.rs"]
mod text_metrics;
#[path = "style_text_spacing_trim.rs"]
mod text_spacing_trim;
#[path = "style_text_transform.rs"]
mod text_transform;
#[path = "style_types.rs"]
mod types;
#[path = "style_value.rs"]
mod value;
#[path = "style_writing_mode.rs"]
mod writing_mode;

pub(super) use clear::CssClear;
pub(super) use outline::CssOutline;
pub(super) use select_background::CssSelectBackground;
pub(super) use taffy_bridge_types::{
    BLOCK_SIZE_PROPERTY_COUNT, BOX_EDGE_COUNT, CssTaffyBoxOverrides, CssTaffyLengthAuto,
};
pub(super) use text_spacing_trim::CssTextSpacingTrim;
pub(super) use types::{
    CssBorderStyle, CssBoxShadow, CssBoxSizing, CssFloat, CssGridTrack, CssGridTrackBreadth,
    CssLength, CssOverflow, CssOverflowAxis, CssPosition, CssStyle, CssTextAlign, CssTextTransform,
    CssVerticalAlign, CssWhiteSpace,
};
pub(super) use writing_mode::{CssTextFlow, CssTextOrientation, CssWritingMode};

#[derive(Clone, Copy)]
enum BoxSide {
    Top,
    Right,
    Bottom,
    Left,
}

impl BoxSide {
    const ALL: [Self; 4] = [Self::Top, Self::Right, Self::Bottom, Self::Left];

    fn name(self) -> &'static str {
        match self {
            Self::Top => "top",
            Self::Right => "right",
            Self::Bottom => "bottom",
            Self::Left => "left",
        }
    }
}

pub(super) fn normalized_property_name(name: &str) -> Cow<'_, str> {
    if name.bytes().any(|byte| byte.is_ascii_uppercase()) {
        Cow::Owned(name.to_ascii_lowercase())
    } else {
        Cow::Borrowed(name)
    }
}

#[cfg(test)]
#[path = "style_tests/box_flow_flex.rs"]
mod box_flow_flex_tests;
#[cfg(test)]
#[path = "style_tests/grid_box_model.rs"]
mod grid_box_model_tests;
#[cfg(test)]
#[path = "style_tests/legacy_attributes.rs"]
mod legacy_attributes_tests;
#[cfg(test)]
#[path = "style_tests/relative_typography.rs"]
mod relative_typography_tests;
#[cfg(test)]
#[path = "style_tests/vertical_align.rs"]
mod vertical_align_tests;
