use super::{
    CssBorderStyle, CssStyle, apply_disabled_select_color, apply_disabled_select_opacity,
    select_style, select_uses_native_arrow,
};

const UA_BORDER_WIDTH: f32 = 1.0;
const NO_BORDER_WIDTH: f32 = 0.0;
const AUTHORED_BORDER_WIDTH: f32 = 3.0;
const DISABLED_SELECT_OPACITY: f32 = 0.7;
const AUTHORED_DISABLED_SELECT_OPACITY: f32 = 0.4;

#[test]
fn select_style_uses_native_frame_defaults() {
    let native = select_style(&CssStyle::browser_default());
    assert_eq!(native.background.as_deref(), Some("#ffffff"));
    assert_eq!(native.border.as_deref(), Some("#767676"));
    assert_eq!(native.border_style, CssBorderStyle::Solid);
    assert_eq!(native.border_width, UA_BORDER_WIDTH);
    assert_eq!(
        (native.padding_left, native.padding_right),
        (NO_BORDER_WIDTH, NO_BORDER_WIDTH)
    );
    assert!(!select_uses_native_arrow(&styled_select("appearance:none")));
}

#[test]
fn select_style_preserves_paintable_backgrounds() {
    assert_eq!(
        styled_select("background:#123456").background.as_deref(),
        Some("#123456")
    );
    assert_eq!(
        styled_select("background:linear-gradient(red, blue)")
            .background
            .as_deref(),
        Some("linear-gradient(red, blue)")
    );
    assert_eq!(
        styled_select("background:url(image.png)")
            .background
            .as_deref(),
        None
    );
    assert_eq!(
        styled_select("background:invalid").background.as_deref(),
        Some("#ffffff")
    );
}

#[test]
fn select_style_distinguishes_none_from_invalid_border_shorthand() {
    let none = styled_select("border:none");
    assert_eq!(none.border_style, CssBorderStyle::None);
    assert_eq!(none.border_width, NO_BORDER_WIDTH);

    let invalid = styled_select("border:invalid");
    assert_eq!(invalid.background.as_deref(), Some("#ffffff"));
    assert_eq!(invalid.border.as_deref(), Some("#767676"));
    assert_eq!(invalid.border_style, CssBorderStyle::Solid);
    assert_eq!(invalid.border_width, UA_BORDER_WIDTH);
}

#[test]
fn select_style_overlays_valid_border_components() {
    let shorthand = styled_select("border:3px solid #abcdef");
    assert_eq!(shorthand.border.as_deref(), Some("#abcdef"));
    assert_eq!(shorthand.border_width, AUTHORED_BORDER_WIDTH);

    let color = styled_select("border-color:#123456");
    assert_eq!(color.border.as_deref(), Some("#123456"));
    assert_eq!(color.border_style, CssBorderStyle::Solid);

    let style = styled_select("border-style:dashed");
    assert_eq!(style.border.as_deref(), Some("#767676"));
    assert_eq!(style.border_style, CssBorderStyle::Dashed);
}

#[test]
fn select_disabled_state_applies_the_ua_text_color() {
    let mut default = select_style(&CssStyle::browser_default());
    apply_disabled_select_color(&mut default, true);
    apply_disabled_select_opacity(&mut default, true);
    assert_eq!(default.color, "#808080");
    assert_eq!(default.opacity, DISABLED_SELECT_OPACITY);

    let mut authored = styled_select("color:#123456;opacity:.4");
    apply_disabled_select_color(&mut authored, true);
    apply_disabled_select_opacity(&mut authored, true);
    assert_eq!(authored.color, "#123456");
    assert_eq!(authored.opacity, AUTHORED_DISABLED_SELECT_OPACITY);
}

fn styled_select(declaration: &str) -> CssStyle {
    let style = CssStyle::from_element(
        "select",
        &[("style".to_string(), declaration.to_string())],
        &CssStyle::browser_default(),
    );
    select_style(&style)
}
