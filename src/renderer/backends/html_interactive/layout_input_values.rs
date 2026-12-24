use super::super::document::{attribute, input_initial_value};
use super::super::style::CssStyle;

pub(super) fn is_checked(attributes: &[(String, String)]) -> bool {
    attribute(attributes, "checked").is_some()
}

pub(super) fn input_value(
    style: &mut super::super::layout::HtmlLayoutRenderer,
    node_id: u64,
    attributes: &[(String, String)],
) -> String {
    style
        .input_values
        .entry(node_id)
        .or_insert_with(|| input_initial_value(attributes))
        .clone()
}

pub(super) fn input_display_value<'a>(
    attributes: &'a [(String, String)],
    value: &'a str,
    style: &CssStyle,
) -> (&'a str, CssStyle) {
    let mut paint = style.clone();
    let text = if value.is_empty()
        && let Some(hint) = attribute(attributes, "placeholder")
    {
        paint.color = "#757575".to_string();
        hint
    } else {
        value
    };
    if !text.is_empty()
        && style.normal_line_height
        && let Some((above, below)) = style.line_metrics(text)
    {
        paint.line_height = (above + below).round();
    }
    (text, paint)
}

#[cfg(test)]
mod tests {
    use super::*;
    #[test]
    fn placeholder_uses_control_typography_and_preserves_entered_text() {
        let style = CssStyle::browser_default();
        let attrs = [("placeholder".to_string(), "入力してください".to_string())];
        let (hint, paint) = input_display_value(&attrs, "", &style);
        assert_eq!(hint, "入力してください");
        assert_eq!(paint.color, "#757575");
        assert_eq!(paint.italic, style.italic);
        let (entered, paint) = input_display_value(&attrs, "山田", &style);
        assert_eq!(entered, "山田");
        assert_eq!(paint.color, style.color);
        let (_, hint_style) = input_display_value(&attrs, "", &style);
        let (_, typed_style) = input_display_value(&[], hint, &style);
        assert_eq!(typed_style.line_height, hint_style.line_height);
        let mut fixed = style.clone();
        fixed.normal_line_height = false;
        fixed.line_height = 31.0;
        assert_eq!(
            input_display_value(&attrs, hint, &fixed).1.line_height,
            31.0
        );
    }
}
