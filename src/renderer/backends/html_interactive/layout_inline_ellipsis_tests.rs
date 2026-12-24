use super::HtmlLayoutRenderer;
use crate::renderer::backends::html_browser::HtmlBrowserViewport;
use crate::renderer::backends::html_document::HtmlDocument;
use std::collections::HashMap;

const TEXT: &str = "折り返さない長いラベルの表示状態を確認する";

fn render(css: &str) -> Result<String, String> {
    render_content(css, TEXT)
}

fn render_content(css: &str, content: &str) -> Result<String, String> {
    let source = format!(
        "<style>p{{width:12em;font-size:16px;white-space:nowrap;{css}}}</style><p>{content}</p>"
    );
    let document = HtmlDocument::parse(&source);
    let nodes = document.interactive_nodes_with_styles(&HashMap::new());
    let viewport = HtmlBrowserViewport {
        width: 620,
        height: 900,
        device_scale_factor: 1.0,
    };
    let layout = HtmlLayoutRenderer::render(&nodes, viewport, 0.0, &HashMap::new(), None)?;
    let svg = roxmltree::Document::parse(&layout.svg).map_err(|error| error.to_string())?;
    Ok(svg
        .descendants()
        .filter(|node| node.is_text() && node.ancestors().any(|n| n.has_tag_name("text")))
        .filter_map(|node| node.text())
        .collect())
}

#[test]
fn block_ellipsis_replaces_the_clipped_tail() -> Result<(), String> {
    let text = render("overflow:hidden;text-overflow:ellipsis")?;
    assert!(text.starts_with('折') && text.ends_with('…'), "{text}");
    assert!(!text.contains("確認する"));
    Ok(())
}

#[test]
fn container_owns_the_ellipsis_even_for_a_nested_text_run() -> Result<(), String> {
    let clipped = "overflow:hidden;text-overflow:ellipsis";
    let child = format!("<span>{TEXT}</span>");
    assert!(render_content(clipped, &child)?.ends_with('…'));
    let child = format!("<span style='{clipped}'>{TEXT}</span>");
    assert_eq!(render_content("overflow:hidden", &child)?, TEXT);
    Ok(())
}

#[test]
fn do_not_shorten_unordered_fragments_individually() -> Result<(), String> {
    let css = "overflow:hidden;text-overflow:ellipsis";
    for content in [format!("{TEXT}<em>!</em>"), format!("{TEXT}עברית")] {
        assert!(!render_content(css, &content)?.contains('…'));
    }
    Ok(())
}

#[test]
fn clipping_defaults_and_visible_overflow_keep_the_whole_run() -> Result<(), String> {
    for css in [
        "overflow:hidden",
        "overflow:hidden;text-overflow:clip",
        "overflow:visible;text-overflow:ellipsis",
        "overflow:hidden;text-overflow:ellipsis;width:50em",
        "overflow:hidden;text-overflow:ellipsis;text-overflow:unset",
        "overflow:hidden;text-overflow:ellipsis;text-overflow:initial",
        "overflow:hidden;text-overflow:ellipsis;text-overflow:clip",
    ] {
        assert_eq!(render(css)?, TEXT, "{css}");
    }
    Ok(())
}

#[test]
fn ellipsis_is_only_inherited_on_explicit_request() {
    let parent = super::CssStyle::from_element(
        "section",
        &[("style".into(), "text-overflow:ELLIPSIS".into())],
        &super::CssStyle::browser_default(),
    );
    assert!(parent.text_overflow_ellipsis);
    let child = |value: &str| {
        super::CssStyle::from_element("p", &[("style".into(), value.into())], &parent)
    };
    assert!(!child("").text_overflow_ellipsis);
    assert!(child("text-overflow:inherit").text_overflow_ellipsis);
    assert!(child("text-overflow:ellipsis;text-overflow:invalid").text_overflow_ellipsis);
}
