use crate::renderer::backends::html_browser::{HtmlBrowserSource, HtmlBrowserViewport};
use crate::renderer::backends::html_interactive::{
    HtmlInteractiveSession,
    tests::{support::current_element_box as box_for, test_error},
};

#[test]
fn inline_badge_uses_parent_strut_and_child_padding_for_baseline() -> Result<(), String> {
    let html = r#"<div id="container" style="font-family:sans-serif;font-size:16px"><span id="badge" style="display:inline-block;font-family:sans-serif;font-size:12px;font-weight:700;padding:4px 10px">Badge</span></div><div id="next">next</div>"#;
    let source = HtmlBrowserSource::new(html, "https://example.test/badge").map_err(test_error)?;
    let viewport = HtmlBrowserViewport::new(620, 900, 1.0).map_err(test_error)?;
    let mut session = HtmlInteractiveSession::start(source, viewport).map_err(test_error)?;
    let container = box_for(&mut session, "container")?;
    let badge = box_for(&mut session, "badge")?;
    let next = box_for(&mut session, "next")?;

    let parent = super::CssStyle::from_element(
        "div",
        &[(
            "style".to_string(),
            "font-family:sans-serif;font-size:16px".to_string(),
        )],
        &super::CssStyle::browser_default(),
    );
    let child = super::CssStyle::from_element(
        "span",
        &[(
            "style".to_string(),
            "display:inline-block;font-family:sans-serif;font-size:12px;font-weight:700;padding:4px 10px"
                .to_string(),
        )],
        &parent,
    );
    let (parent_ascent, parent_descent) = parent.line_metrics("strut").ok_or("parent metrics")?;
    let (child_ascent, child_descent) = child.line_metrics("Badge").ok_or("child metrics")?;
    let expected_baseline = parent_ascent.max(4.0 + child_ascent);
    let expected_descent = ((parent_ascent + parent_descent).round() - parent_ascent)
        .max(4.0 + (child_ascent + child_descent).round() - child_ascent);
    let expected_line_height = expected_baseline + expected_descent;

    assert_eq!(
        badge.y,
        container.y + expected_baseline - (4.0 + child_ascent)
    );
    assert_eq!(next.y, container.y + expected_line_height);
    Ok(())
}
