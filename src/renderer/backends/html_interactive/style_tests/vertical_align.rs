use super::{CssStyle, CssVerticalAlign};

#[test]
fn vertical_align_uses_css_initial_and_html_table_ua_values() {
    let initial = CssStyle::browser_default();
    assert_eq!(initial.vertical_align, CssVerticalAlign::Baseline);

    let group = CssStyle::from_element("tbody", &[], &initial);
    assert_eq!(group.vertical_align, CssVerticalAlign::Middle);
    let row = CssStyle::from_element("tr", &[], &group);
    assert_eq!(row.vertical_align, CssVerticalAlign::Middle);
    let cell = CssStyle::from_element("td", &[], &row);
    assert_eq!(cell.vertical_align, CssVerticalAlign::Middle);
}

#[test]
fn vertical_align_row_and_cell_follow_author_group_override() {
    let group = CssStyle::from_element(
        "tbody",
        &[("style".to_string(), "vertical-align: top".to_string())],
        &CssStyle::browser_default(),
    );
    let row = CssStyle::from_element("tr", &[], &group);
    let cell = CssStyle::from_element("td", &[], &row);
    assert_eq!(group.vertical_align, CssVerticalAlign::Top);
    assert_eq!(row.vertical_align, CssVerticalAlign::Top);
    assert_eq!(cell.vertical_align, CssVerticalAlign::Top);
}

#[test]
fn generic_parent_keeps_css_initial_vertical_align() {
    let parent = CssStyle::browser_default();
    let child = CssStyle::from_element("div", &[], &parent);
    assert_eq!(parent.vertical_align, CssVerticalAlign::Baseline);
    assert_eq!(child.vertical_align, CssVerticalAlign::Baseline);
}

#[test]
fn vertical_align_author_values_support_inherit_initial_and_invalid_preservation() {
    let group = CssStyle::from_element("tbody", &[], &CssStyle::browser_default());
    let row = CssStyle::from_element("tr", &[], &group);
    assert_eq!(group.vertical_align, CssVerticalAlign::Middle);
    assert_eq!(row.vertical_align, CssVerticalAlign::Middle);

    let inherit = CssStyle::from_attributes(
        &[("style".to_string(), "vertical-align: inherit".to_string())],
        &row,
    );
    assert_eq!(inherit.vertical_align, CssVerticalAlign::Middle);

    let initial = CssStyle::from_attributes(
        &[("style".to_string(), "vertical-align: initial".to_string())],
        &row,
    );
    assert_eq!(initial.vertical_align, CssVerticalAlign::Baseline);

    let invalid = CssStyle::from_attributes(
        &[(
            "style".to_string(),
            "vertical-align: top; vertical-align: unsupported".to_string(),
        )],
        &row,
    );
    assert_eq!(invalid.vertical_align, CssVerticalAlign::Top);
}
