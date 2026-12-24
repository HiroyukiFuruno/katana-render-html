use crate::renderer::backends::html_browser::{HtmlBrowserSource, HtmlBrowserViewport};
use crate::renderer::backends::html_interactive::{
    HtmlInteractiveSession,
    tests::{support::current_element_box as box_for, test_error},
};

#[test]
fn native_field_aligns_with_button_text_in_the_same_row() -> Result<(), String> {
    let html = r#"<form><input id="field" value="0"><button id="button">実行</button></form>"#;
    let source = HtmlBrowserSource::new(html, "https://example.test/form").map_err(test_error)?;
    let viewport = HtmlBrowserViewport::new(620, 900, 1.0).map_err(test_error)?;
    let mut session = HtmlInteractiveSession::start(source, viewport).map_err(test_error)?;
    let input = box_for(&mut session, "field")?;
    let button = box_for(&mut session, "button")?;
    assert_eq!(input.x + input.width, button.x);
    assert_eq!(input.height, 21.0);
    let svg = session.layout().map_err(test_error)?.svg;
    assert_eq!(
        painted_baseline(&svg, "0")?,
        painted_baseline(&svg, "実行")?
    );
    Ok(())
}

fn painted_baseline(svg: &str, text: &str) -> Result<f32, String> {
    let document = roxmltree::Document::parse(svg).map_err(|err| err.to_string())?;
    let mut matching = document
        .descendants()
        .filter(|node| node.has_tag_name("text") && node.text() == Some(text));
    let label = matching
        .next()
        .ok_or_else(|| format!("missing painted text {text}"))?;
    assert!(matching.next().is_none(), "duplicate painted text {text}");
    label
        .attribute("y")
        .ok_or_else(|| format!("missing baseline for {text}"))?
        .parse()
        .map_err(|_| format!("invalid baseline for {text}"))
}
