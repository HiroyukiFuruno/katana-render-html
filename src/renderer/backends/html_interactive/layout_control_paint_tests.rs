use super::{ControlLayout, button_text_layout, flex_center_axes};
use crate::renderer::backends::html_interactive::{
    style::{CssBorderStyle, CssStyle},
    text_metrics::text_width,
};
use taffy::style::{AlignItems, Display, FlexDirection, JustifyContent};

#[test]
fn parsed_center_axes_preserve_safety_and_direction() {
    let alignments = [
        (None, false),
        (Some("center"), true),
        (Some("unsafe center"), true),
        (Some("safe center"), false),
        (Some("end"), false),
        (Some("unsafe end"), false),
        (Some("safe end"), false),
        (Some("flex-end"), false),
        (Some("unsafe flex-end"), false),
        (Some("safe flex-end"), false),
    ];
    for (direction, row_axis) in [
        ("row", true),
        ("row-reverse", true),
        ("column", false),
        ("column-reverse", false),
    ] {
        for property in ["align-items", "justify-content"] {
            for (alignment, centered) in alignments {
                assert_parsed_center_case(direction, row_axis, property, alignment, centered);
            }
        }
    }
}

fn assert_parsed_center_case(
    direction: &str,
    row_axis: bool,
    property: &str,
    alignment: Option<&str>,
    centered: bool,
) {
    let mut style = parsed_center_style(direction, property, alignment);
    let horizontal = row_axis == (property == "justify-content");
    let expected = if horizontal {
        (centered, false)
    } else {
        (false, centered)
    };
    assert_eq!(
        flex_center_axes(&style),
        Some(expected),
        "{direction} {property}: {alignment:?}"
    );
    style.apply("display", "block");
    assert_eq!(flex_center_axes(&style), None);
}

fn parsed_center_style(direction: &str, property: &str, alignment: Option<&str>) -> CssStyle {
    let mut style = CssStyle::browser_default();
    style.apply("display", "flex");
    style.apply("flex-direction", direction);
    assert_eq!(style.align_items, None);
    assert_eq!(style.justify_content, None);
    if let Some(alignment) = alignment {
        style.apply(property, alignment);
        assert!(
            style.align_items.is_some() || style.justify_content.is_some(),
            "{property}: {alignment}"
        );
    }
    style
}

#[test]
fn column_flex_centers_button_text_on_cross_and_main_axes() {
    let mut style = CssStyle::browser_default();
    style.display = Display::Flex;
    style.flex_direction = FlexDirection::Column;
    style.align_items = Some(AlignItems::CENTER);
    style.justify_content = Some(JustifyContent::CENTER);
    style.border_width = 1.0;
    style.border_style = CssBorderStyle::Solid;
    let layout = ControlLayout {
        x: 0.0,
        y: 0.0,
        width: 40.0,
        height: 40.0,
        style: &style,
    };

    let text_layout = button_text_layout("‹", layout);
    let measured_width = text_width("‹", &style);

    assert!((text_layout.x - (20.0 - measured_width / 2.0)).abs() <= f32::EPSILON);
    assert!((text_layout.width - measured_width).abs() <= f32::EPSILON);
    assert!((text_layout.y - 1.0).abs() <= f32::EPSILON);
    assert!((text_layout.height - 38.0).abs() <= f32::EPSILON);
}

#[test]
fn row_flex_only_horizontally_centers_button_text() {
    let mut style = CssStyle::browser_default();
    style.display = Display::Flex;
    style.flex_direction = FlexDirection::Row;
    style.padding_top = 2.0;
    style.line_height = 14.0;
    style.justify_content = Some(JustifyContent::CENTER);
    let layout = ControlLayout {
        x: 0.0,
        y: 0.0,
        width: 40.0,
        height: 20.0,
        style: &style,
    };
    let text = "abc";

    let text_layout = button_text_layout(text, layout);
    let measured_width = text_width(text, &style);
    let content_width = style.content_width(layout.width);
    let expected_x = style.border_left_width()
        + style.padding_left
        + (content_width - measured_width.min(content_width)) / 2.0;

    assert!((text_layout.x - expected_x).abs() <= f32::EPSILON);
    assert_eq!(text_layout.width, measured_width.min(content_width));
    assert!((text_layout.y - 2.0).abs() <= f32::EPSILON);
    assert_eq!(text_layout.height, 14.0);
}

#[test]
fn column_flex_only_vertically_centers_button_text() {
    let mut style = CssStyle::browser_default();
    style.display = Display::Flex;
    style.flex_direction = FlexDirection::Column;
    style.justify_content = Some(JustifyContent::CENTER);
    style.border_width = 0.0;
    style.padding_top = 0.0;
    let layout = ControlLayout {
        x: 0.0,
        y: 5.0,
        width: 40.0,
        height: 40.0,
        style: &style,
    };

    let text_layout = button_text_layout("abc", layout);
    let expected_y = layout.y + style.border_top_width() + style.padding_top;
    let expected_x = layout.x + style.border_left_width() + style.padding_left;

    assert_eq!(text_layout.x, expected_x);
    assert_eq!(text_layout.y, expected_y);
    assert_eq!(text_layout.height, style.content_height(layout.height));
    assert_eq!(
        text_layout.width,
        text_width("abc", &style).min(style.content_width(layout.width))
    );
}

#[test]
fn button_text_uses_asymmetric_border_and_padding_instead_of_a_fixed_offset() {
    let style = CssStyle::from_attributes(
        &[(
            "style".into(),
            "border:2px solid black;padding:1px 7px 1px 5px".into(),
        )],
        &CssStyle::browser_default(),
    );
    let layout = ControlLayout {
        x: 3.0,
        y: 0.0,
        width: 50.0,
        height: 27.0,
        style: &style,
    };
    let text = button_text_layout("保存", layout);
    assert_eq!(text.x, 10.0);
    assert_eq!(text.width, 34.0);
}
