use super::{CssStyle, CssTextAlign, CssVerticalAlign};

#[test]
fn paragraph_default_margins_are_one_em_and_author_reset_wins() {
    let mut inherited = CssStyle::browser_default();
    inherited.font_size = 20.0;
    let style = CssStyle::from_element("p", &[], &inherited);
    assert_eq!((style.margin_top, style.margin_bottom), (20.0, 20.0));
    let style = CssStyle::from_element(
        "p",
        &[("style".to_string(), "margin:0".to_string())],
        &inherited,
    );
    assert_eq!((style.margin_top, style.margin_bottom), (0.0, 0.0));
}

#[test]
fn legacy_table_attributes_are_applied_before_author_css() {
    let inherited = CssStyle::browser_default();
    assert_legacy_table_style(&inherited);
    assert_author_table_style_wins(&inherited);
    assert_legacy_cell_style(&inherited);
    assert_legacy_font_style(&inherited);
}

fn assert_legacy_table_style(inherited: &CssStyle) {
    let legacy = CssStyle::from_element(
        "table",
        &[
            ("width".to_string(), "80%".to_string()),
            ("height".to_string(), "120px".to_string()),
            ("border".to_string(), "1".to_string()),
            ("cellpadding".to_string(), "2".to_string()),
            ("cellspacing".to_string(), "0".to_string()),
            ("bgcolor".to_string(), "#e6e6e6".to_string()),
        ],
        inherited,
    );
    assert_eq!(legacy.explicit_width(1_000.0), Some(800.0));
    assert_eq!(legacy.children_height(), Some(118.0));
    assert!(legacy.legacy_table_border);
    assert_eq!(legacy.legacy_table_cell_padding, Some(2.0));
    assert_eq!(legacy.legacy_table_cell_spacing, Some(0.0));
    assert_eq!(legacy.background.as_deref(), Some("#e6e6e6"));
    let nested = CssStyle::from_element("table", &[], &legacy);
    assert_eq!(nested.legacy_table_cell_padding, None);
    assert_eq!(nested.legacy_table_cell_spacing, None);
}

fn assert_author_table_style_wins(inherited: &CssStyle) {
    let style = CssStyle::from_element(
        "table",
        &[
            ("bgcolor".to_string(), "#e6e6e6".to_string()),
            (
                "style".to_string(),
                "background-color:#111111;width:40%".to_string(),
            ),
        ],
        inherited,
    );
    assert_eq!(style.background.as_deref(), Some("#111111"));
    assert_eq!(style.explicit_width(1_000.0), Some(400.0));
}

fn assert_legacy_cell_style(inherited: &CssStyle) {
    let cell = CssStyle::from_element(
        "th",
        &[
            ("width".to_string(), "4%".to_string()),
            ("height".to_string(), "20px".to_string()),
            ("align".to_string(), "center".to_string()),
            ("valign".to_string(), "bottom".to_string()),
        ],
        inherited,
    );
    // HTML のセル幅は内容に適用され、既定の左右1pxの余白が外寸に加算される。
    let outer = cell.explicit_width(1_000.0);
    assert_eq!(outer, Some(42.0));
    assert_eq!(outer.map(|width| cell.content_width(width)), Some(40.0));
    assert_eq!(cell.children_height(), Some(20.0));
    assert_eq!(cell.text_align, CssTextAlign::Center);
    assert_eq!(cell.vertical_align, CssVerticalAlign::Bottom);
}

fn assert_legacy_font_style(inherited: &CssStyle) {
    let font = CssStyle::from_element(
        "font",
        &[("face".to_string(), "Arial".to_string())],
        inherited,
    );
    assert_eq!(font.font_family, "Arial");
}

#[test]
fn code_user_agent_font_applies_before_author_typography() {
    let inherited = CssStyle::browser_default();
    let default_style = CssStyle::from_element("code", &[], &inherited);
    assert_eq!(default_style.font_family, "monospace");
    let authored = CssStyle::from_element(
        "code",
        &[("style".to_string(), "font-family: Helvetica".to_string())],
        &inherited,
    );
    assert_eq!(authored.font_family, "Helvetica");
    let boxed = CssStyle::from_element(
        "code",
        &[(
            "style".to_string(),
            "background:#eee;padding:2px".to_string(),
        )],
        &inherited,
    );
    assert_eq!(boxed.font_family, "monospace");
}
