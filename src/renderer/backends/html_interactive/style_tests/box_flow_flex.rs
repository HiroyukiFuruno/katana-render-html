use super::{CssGridTrack, CssLength, CssStyle};

fn parsed_flow_style() -> CssStyle {
    CssStyle::from_attributes(
            &[(
                "style".to_string(),
                "display:grid;gap:12px;grid-template-columns:repeat(3,1fr);flex-direction:column;flex-wrap:wrap;flex-grow:2;flex-shrink:0;align-items:center;justify-content:space-between".to_string(),
            )],
            &CssStyle::browser_default(),
        )
}

fn parsed_flex_style(value: &str) -> CssStyle {
    CssStyle::from_attributes(
        &[("style".to_string(), format!("flex:{value}"))],
        &CssStyle::browser_default(),
    )
}

#[test]
fn box_shorthands_expand_and_longhands_override_individual_edges() {
    let attributes = vec![(
        "style".to_string(),
        "padding: 1px 2px 3px 4px; margin: -5px 6px 7px; padding-left: 9px; margin-right: 8px"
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
        [1.0, 2.0, 3.0, 9.0]
    );
    assert_eq!(
        [
            style.margin_top,
            style.margin_right,
            style.margin_bottom,
            style.margin_left,
        ],
        [-5.0, 8.0, 7.0, 6.0]
    );
}

#[test]
fn invalid_box_shorthand_does_not_erase_existing_edges() {
    let attributes = vec![(
        "style".to_string(),
        "margin-top: 3px; margin-bottom: 4px; margin: var(--missing)".to_string(),
    )];
    let style = CssStyle::from_attributes(&attributes, &CssStyle::browser_default());

    assert_eq!(style.margin_top, 3.0);
    assert_eq!(style.margin_bottom, 4.0);
}

#[test]
fn flow_properties_parse_into_typed_layout_values() {
    let style = parsed_flow_style();

    assert_eq!(style.display, taffy::style::Display::Grid);
    assert_eq!(style.gap, 12.0);
    assert_eq!(style.row_gap, Some(12.0));
    assert_eq!(style.flow_column_gap, Some(12.0));
    assert_eq!(
        style.grid_template_columns,
        vec![CssGridTrack::Fraction(1.0); 3]
    );
    assert_eq!(style.flex_direction, taffy::style::FlexDirection::Column);
    assert_eq!(style.flex_wrap, taffy::style::FlexWrap::Wrap);
}

#[test]
fn gap_shorthand_expands_two_values_and_longhands_follow_source_order() {
    let style = CssStyle::from_attributes(
        &[(
            "style".to_string(),
            "gap: 6px 20px; row-gap: 8px; column-gap: 24px".to_string(),
        )],
        &CssStyle::browser_default(),
    );
    assert_eq!(style.gap, 6.0);
    assert_eq!(style.row_gap, Some(8.0));
    assert_eq!(style.flow_column_gap, Some(24.0));
    assert_eq!(style.column_gap, 24.0);
}

#[test]
fn invalid_gap_values_do_not_erase_valid_values() {
    let style = CssStyle::from_attributes(
        &[(
            "style".to_string(),
            "gap: 6px 20px; gap: -1px; gap: 1px 2px 3px; row-gap: nope".to_string(),
        )],
        &CssStyle::browser_default(),
    );
    assert_eq!(style.gap, 6.0);
    assert_eq!(style.row_gap, Some(6.0));
    assert_eq!(style.flow_column_gap, Some(20.0));
}

#[test]
fn normal_multicolumn_gap_is_one_em_while_flow_gap_is_zero() {
    let style = CssStyle::from_attributes(
        &[(
            "style".to_string(),
            "display:grid;font-size:20px".to_string(),
        )],
        &CssStyle::browser_default(),
    );
    assert_eq!(style.column_gap, 20.0);
    assert_eq!(style.row_gap, None);
    assert_eq!(style.flow_column_gap, None);
    assert_eq!(style.gap, 0.0);
}

#[test]
fn normal_gap_values_use_zero_for_flow_and_one_em_for_multicolumn() {
    let style = CssStyle::from_attributes(
        &[(
            "style".to_string(),
            "display:flex;font-size:20px;gap:normal;column-gap:normal".to_string(),
        )],
        &CssStyle::browser_default(),
    );
    assert_eq!(style.gap, 0.0);
    assert_eq!(style.row_gap, Some(0.0));
    assert_eq!(style.flow_column_gap, Some(0.0));
    assert_eq!(style.column_gap, 20.0);
}

#[test]
fn flow_alignment_and_flex_factors_parse_into_typed_values() {
    let style = parsed_flow_style();

    assert_eq!(style.flex_grow, 2.0);
    assert_eq!(style.flex_shrink, 0.0);
    assert_eq!(style.flex_basis, None);
    assert_eq!(style.align_items, Some(taffy::style::AlignItems::CENTER));
    assert_eq!(
        style.justify_content,
        Some(taffy::style::JustifyContent::SPACE_BETWEEN)
    );
}

#[test]
fn flex_shorthand_sets_browser_compatible_grow_shrink_and_basis() {
    let one = parsed_flex_style("1");
    assert_eq!(one.flex_grow, 1.0);
    assert_eq!(one.flex_shrink, 1.0);
    assert_eq!(one.flex_basis, Some(CssLength::Percent(0.0)));

    let explicit = parsed_flex_style("2 0 25%");
    assert_eq!(explicit.flex_grow, 2.0);
    assert_eq!(explicit.flex_shrink, 0.0);
    assert_eq!(explicit.flex_basis, Some(CssLength::Percent(0.25)));
}

#[test]
fn flex_shorthand_keywords_and_explicit_basis_use_browser_defaults() {
    let auto = parsed_flex_style("auto");
    assert_eq!(
        (auto.flex_grow, auto.flex_shrink, auto.flex_basis),
        (1.0, 1.0, None)
    );
    let none = parsed_flex_style("none");
    assert_eq!(
        (none.flex_grow, none.flex_shrink, none.flex_basis),
        (0.0, 0.0, None)
    );
    let initial = parsed_flex_style("initial");
    assert_eq!(
        (initial.flex_grow, initial.flex_shrink, initial.flex_basis),
        (0.0, 1.0, None)
    );

    let basis = CssStyle::from_attributes(
        &[("style".to_string(), "flex-basis:40px".to_string())],
        &CssStyle::browser_default(),
    );
    assert_eq!(basis.flex_basis, Some(CssLength::Px(40.0)));
}
