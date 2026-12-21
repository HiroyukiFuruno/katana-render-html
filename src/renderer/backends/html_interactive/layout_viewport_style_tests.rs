use super::*;
fn viewport_overflow_policy(
    nodes: &[HtmlDocumentNode],
    inherited: &CssStyle,
) -> HtmlViewportOverflowPolicy {
    viewport_styles(nodes, inherited).overflow
}

fn element(
    node_id: u64,
    tag: &str,
    style: &str,
    children: Vec<HtmlDocumentNode>,
) -> HtmlDocumentNode {
    HtmlDocumentNode::Element {
        node_id,
        tag: tag.to_string(),
        attributes: vec![("style".to_string(), style.to_string())],
        children,
    }
}

fn html(children: Vec<HtmlDocumentNode>, style: &str) -> Vec<HtmlDocumentNode> {
    vec![
        HtmlDocumentNode::Text("prefix".to_string()),
        element(1, "html", style, children),
    ]
}

#[test]
fn displayed_direct_body_is_the_source_when_html_is_visible() {
    let nodes = html(
        vec![
            element(2, "div", "overflow: scroll", vec![]),
            element(3, "body", "overflow-x: scroll; overflow-y: clip", vec![]),
        ],
        "overflow: visible",
    );

    assert_eq!(
        viewport_overflow_policy(&nodes, &CssStyle::browser_default()),
        HtmlViewportOverflowPolicy {
            source_node_id: Some(3),
            axes: (
                HtmlBrowserOverflowPolicy::Scroll,
                HtmlBrowserOverflowPolicy::Hidden,
            ),
        }
    );
}

#[test]
fn non_visible_html_prevents_body_propagation() {
    let nodes = html(
        vec![element(3, "body", "overflow: scroll", vec![])],
        "overflow-x: clip; overflow-y: auto",
    );

    assert_eq!(
        viewport_overflow_policy(&nodes, &CssStyle::browser_default()),
        HtmlViewportOverflowPolicy {
            source_node_id: Some(1),
            axes: (
                HtmlBrowserOverflowPolicy::Hidden,
                HtmlBrowserOverflowPolicy::Auto,
            ),
        }
    );
}

#[test]
fn hidden_or_nested_body_does_not_propagate() {
    let nodes = html(
        vec![
            element(2, "body", "display: none; overflow: scroll", vec![]),
            element(
                4,
                "section",
                "",
                vec![element(5, "body", "overflow: scroll", vec![])],
            ),
        ],
        "overflow: visible",
    );

    assert_eq!(
        viewport_overflow_policy(&nodes, &CssStyle::browser_default()),
        HtmlViewportOverflowPolicy {
            source_node_id: Some(1),
            axes: DEFAULT_VIEWPORT_OVERFLOW,
        }
    );
}

#[test]
fn missing_or_hidden_html_uses_empty_viewport_policy() {
    assert_eq!(
        viewport_overflow_policy(
            &[HtmlDocumentNode::Text("only text".to_string())],
            &CssStyle::browser_default()
        ),
        HtmlViewportOverflowPolicy {
            source_node_id: None,
            axes: DEFAULT_VIEWPORT_OVERFLOW,
        }
    );
    assert_eq!(
        viewport_overflow_policy(
            &html(
                vec![element(2, "body", "overflow: scroll", vec![])],
                "display: none"
            ),
            &CssStyle::browser_default(),
        ),
        HtmlViewportOverflowPolicy {
            source_node_id: None,
            axes: DEFAULT_VIEWPORT_OVERFLOW,
        }
    );
}

#[test]
fn canvas_background_uses_first_direct_body_only_if_html_is_transparent() {
    let body = element(3, "body", "margin:12px;background:#edf2f7", vec![]);
    let inherited = CssStyle::browser_default();
    for style in ["", "background:transparent", "overflow:hidden"] {
        let nodes = html(vec![body.clone()], style);
        assert_eq!(
            viewport_styles(&nodes, &inherited).background,
            Some(CanvasBackground {
                root_node_id: 1,
                owner_node_id: 3,
                fill: "#edf2f7".into()
            })
        );
    }
    let nodes = html(vec![body.clone()], "background:#fff");
    assert_eq!(
        viewport_styles(&nodes, &inherited)
            .background
            .map(|b| b.owner_node_id),
        Some(1)
    );
    let nested = html(vec![element(2, "section", "", vec![body])], "");
    assert_eq!(viewport_styles(&nested, &inherited).background, None);
}
