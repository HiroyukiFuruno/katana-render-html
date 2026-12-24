use super::FontShorthandParser;
use crate::renderer::backends::html_interactive::style::CssStyle;

#[test]
fn font_shorthand_with_missing_family_keeps_style_unchanged() {
    let mut style = CssStyle::browser_default();
    let original = (
        style.font_size,
        style.line_height,
        style.font_family.clone(),
        style.font_weight,
        style.italic,
    );

    style.apply_typography_property("font", "italic 16px");

    assert_eq!(
        (
            style.font_size,
            style.line_height,
            style.font_family,
            style.font_weight,
            style.italic,
        ),
        original
    );
}

#[test]
fn font_shorthand_with_invalid_style_token_preserves_style() {
    let mut style = CssStyle::browser_default();
    let original = (
        style.font_size,
        style.line_height,
        style.font_family.clone(),
    );

    style.apply_typography_property("font", "invalid 16px serif");

    assert_eq!(
        (style.font_size, style.line_height, style.font_family,),
        original
    );
    assert!(FontShorthandParser::style(&["invalid"], style.font_weight).is_none());
}

#[test]
fn invalid_text_spacing_trim_preserves_the_previous_valid_assignment() {
    let mut style = CssStyle::browser_default();
    assert!(style.apply_typography_property("text-spacing-trim", "space-all"));
    let previous = style.text_spacing_trim;
    assert!(style.apply_typography_property("text-spacing-trim", "unsupported"));
    assert_eq!(style.text_spacing_trim, previous);
}
