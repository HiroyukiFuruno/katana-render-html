use crate::renderer::backends::html_browser::{HtmlBrowserSource, HtmlBrowserViewport};
use crate::renderer::backends::html_interactive::{
    HtmlInteractiveSession,
    tests::{support::current_element_box as box_for, test_error},
};

#[test]
fn native_field_aligns_with_button_text_in_the_same_row() -> Result<(), String> {
    let html = r#"<form><input id="field"><button id="button">実行</button></form>"#;
    let source = HtmlBrowserSource::new(html, "https://example.test/form").map_err(test_error)?;
    let viewport = HtmlBrowserViewport::new(620, 900, 1.0).map_err(test_error)?;
    let mut session = HtmlInteractiveSession::start(source, viewport).map_err(test_error)?;
    let input = box_for(&mut session, "field")?;
    let button = box_for(&mut session, "button")?;
    assert_eq!(input.x + input.width, button.x);
    assert_eq!(input.height, 21.0);
    let control = super::ua_control_style(&super::CssStyle::browser_default());
    let (ascent, descent) = control.line_metrics("実行").ok_or("button font")?;
    let (latin, below) = control.line_metrics("0").ok_or("input font")?;
    let input_baseline = input.y + (input.height - (latin + below).round()) / 2.0 + latin.round();
    let button_baseline =
        button.y + (button.height - (ascent + descent).round()) / 2.0 + ascent.round();
    assert_eq!(input_baseline, button_baseline);
    Ok(())
}
