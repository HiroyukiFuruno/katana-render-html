use super::super::constants::{DEFAULT_FONT_SIZE, LINE_HEIGHT_FACTOR};
use super::{CssBoxSizing, CssGridTrack, CssLength, CssOverflow, CssStyle, CssTextAlign};

#[test]
fn padding_longhands_and_invalid_extensions_preserve_each_edge() {
    let attributes = vec![(
            "style".to_string(),
            "padding: 1px; padding-top: 2px; padding-right: 3px; padding-bottom: 4px; padding-inline: 9px; margin-inline: 9px; padding: 1px 2px 3px 4px 5px"
                .to_string(),
        )];
    let style = CssStyle::from_attributes(&attributes, &CssStyle::browser_default());

    assert_eq!(
        [
            style.padding_top,
            style.padding_right,
            style.padding_bottom,
            style.padding_left,
        ],
        [2.0, 3.0, 4.0, 1.0]
    );
}

#[test]
fn alternate_relative_and_grid_values_resolve_without_fallbacks() {
    let attributes = vec![(
        "style".to_string(),
        "padding: 2px 3px; font-size: 125%; line-height: 150%; grid-template-columns: 1fr 2fr 1fr"
            .to_string(),
    )];
    let style = CssStyle::from_attributes(&attributes, &CssStyle::browser_default());
    assert_eq!(style.padding_top, 2.0);
    assert_eq!(style.padding_right, 3.0);
    assert_eq!(style.font_size, 20.0);
    assert_eq!(style.line_height, 30.0);
    assert_eq!(
        style.grid_template_columns,
        vec![
            CssGridTrack::Fraction(1.0),
            CssGridTrack::Fraction(2.0),
            CssGridTrack::Fraction(1.0),
        ]
    );

    let normal = vec![("style".to_string(), "line-height: normal".to_string())];
    let normal = CssStyle::from_attributes(&normal, &CssStyle::browser_default());
    assert_eq!(normal.line_height, DEFAULT_FONT_SIZE * LINE_HEIGHT_FACTOR);

    let em = vec![("style".to_string(), "line-height: 2em".to_string())];
    let em = CssStyle::from_attributes(&em, &CssStyle::browser_default());
    assert_eq!(em.line_height, DEFAULT_FONT_SIZE * 2.0);
}

#[test]
fn grid_tracks_preserve_declared_sizes() {
    let attributes = vec![(
        "style".to_string(),
        "display:grid; grid-template-columns: 100px max-content 2fr 25%".to_string(),
    )];
    let style = CssStyle::from_attributes(&attributes, &CssStyle::browser_default());
    assert_eq!(
        style.grid_template_columns,
        vec![
            CssGridTrack::Length(100.0),
            CssGridTrack::MaxContent,
            CssGridTrack::Fraction(2.0),
            CssGridTrack::Percent(0.25),
        ]
    );
}

#[test]
fn grid_repeat_expands_each_declared_track() {
    let repeat = vec![(
        "style".to_string(),
        "grid-template-columns: repeat(2, 80px 1fr)".to_string(),
    )];
    let repeat = CssStyle::from_attributes(&repeat, &CssStyle::browser_default());
    assert_eq!(
        repeat.grid_template_columns,
        vec![
            CssGridTrack::Length(80.0),
            CssGridTrack::Fraction(1.0),
            CssGridTrack::Length(80.0),
            CssGridTrack::Fraction(1.0),
        ]
    );
}

#[test]
fn invalid_grid_tracks_preserve_the_inherited_template() {
    let attributes = vec![(
        "style".to_string(),
        "grid-template-columns: minmax(broken)".to_string(),
    )];
    let inherited = CssStyle::browser_default();
    let style = CssStyle::from_attributes(&attributes, &inherited);

    assert_eq!(style.grid_template_columns, inherited.grid_template_columns);
}

#[test]
fn typed_content_box_properties_preserve_browser_box_model() {
    let attributes = vec![(
            "style".to_string(),
            "width: 100px; padding: 10px; border: 2px solid #123456; border-radius: 6px; overflow: hidden"
                .to_string(),
        )];
    let content_box = CssStyle::from_attributes(&attributes, &CssStyle::browser_default());

    assert_eq!(content_box.box_sizing, CssBoxSizing::ContentBox);
    assert_eq!(content_box.explicit_width(300.0), Some(124.0));
    assert_eq!(content_box.content_width(124.0), 100.0);
    assert_eq!(content_box.border_width, 2.0);
    assert_eq!(content_box.border_radius, CssLength::Px(6.0));
    assert_eq!(content_box.overflow, CssOverflow::Clip);
}

#[test]
fn typed_typography_properties_preserve_browser_values() {
    let attributes = vec![(
            "style".to_string(),
            "font-family: Inter, sans-serif; font-style: italic; text-align: center; letter-spacing: 2px"
                .to_string(),
        )];
    let style = CssStyle::from_attributes(&attributes, &CssStyle::browser_default());

    assert_eq!(style.font_family, "Inter, sans-serif");
    assert!(style.italic);
    assert_eq!(style.text_align, CssTextAlign::Center);
    assert_eq!(style.letter_spacing, 2.0);
}

#[test]
fn typed_border_box_dimensions_preserve_browser_box_model() {
    let attributes = vec![(
            "style".to_string(),
            "box-sizing: border-box; width: 100px; padding: 10px; border-width: 2px; border-style: solid".to_string(),
        )];
    let border_box = CssStyle::from_attributes(&attributes, &CssStyle::browser_default());
    assert_eq!(border_box.box_sizing, CssBoxSizing::BorderBox);
    assert_eq!(border_box.explicit_width(300.0), Some(100.0));
    assert_eq!(border_box.content_width(100.0), 76.0);
}
