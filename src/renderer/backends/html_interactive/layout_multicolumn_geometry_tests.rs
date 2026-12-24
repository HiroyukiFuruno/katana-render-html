use super::*;

#[test]
fn oversized_first_item_stays_in_the_first_column() {
    assert!(!should_break_column(&break_context(
        0, 2, 0.0, 300.0, 200.0
    )));
}

#[test]
fn final_column_does_not_create_an_extra_column() {
    assert!(!should_break_column(&break_context(
        1, 2, 100.0, 100.0, 150.0
    )));
}

#[test]
fn column_width_limits_count_and_distributes_gap() {
    let mut style = CssStyle::browser_default();
    style.apply("column-width", "100px");
    style.apply("column-gap", "20px");
    style.apply("column-count", "4");

    assert_eq!(column_geometry(&style, 320.0), (2, 20.0, 150.0));
}

#[test]
fn invalid_negative_gap_uses_default_and_narrow_columns_keep_minimum_width() {
    let mut style = CssStyle::browser_default();
    style.apply("column-count", "3");
    style.apply("column-gap", "-10px");

    let (count, gap, width) = column_geometry(&style, 0.0);
    assert_eq!((count, gap), (3, 16.0));
    assert_eq!(width, MIN_COLUMN_WIDTH);
}

#[test]
fn flow_items_ignores_only_whitespace_text_nodes() {
    let children = [
        HtmlDocumentNode::Text(" \n\t".to_owned()),
        HtmlDocumentNode::Text("content".to_owned()),
    ];

    assert_eq!(flow_items(&children).len(), 1);
    assert!(matches!(flow_items(&children)[0], HtmlDocumentNode::Text(text) if text == "content"));
}

fn break_context(
    column: usize,
    count: usize,
    current_y: f32,
    item_height: f32,
    column_height: f32,
) -> ColumnBreakContext {
    ColumnBreakContext {
        column,
        count,
        current_y,
        origin_y: 0.0,
        item_height,
        column_height,
    }
}

#[test]
fn one_column_retains_fractional_height_before_the_next_block() {
    let mut style = CssStyle::browser_default();
    style.apply("column-count", "2");
    style.apply("column-width", "280px");
    style.apply("column-gap", "32px");
    let (count, _, _) = column_geometry(&style, 542.0);
    assert_eq!(count, 1);
    let six_paragraphs = (88.78125 + 16.0) * 6.0;
    assert_eq!(balanced_column_height(six_paragraphs, count), 628.6875);
    assert_eq!(balanced_column_height(six_paragraphs, 2), 315.0);
}
