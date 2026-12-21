use super::{CssStyle, HtmlDocumentNode, inline_box_metrics};

#[test]
fn inline_gif_produces_atomic_metrics_from_real_image_input() {
    let node = HtmlDocumentNode::Element {
        node_id: 1,
        tag: "img".to_owned(),
        attributes: vec![
            (
                "src".to_owned(),
                "data:image/gif;base64,R0lGODlhAQABAIAAAAAAAP///ywAAAAAAQABAAACAUwAOw==".to_owned(),
            ),
            (
                "style".to_owned(),
                "display:inline-block;width:20px".to_owned(),
            ),
        ],
        children: vec![],
    };
    let metrics = inline_box_metrics(&node, &CssStyle::browser_default(), 100.0)
        .expect("a visible inline image should have atomic metrics");

    assert_eq!(metrics.width, 20.0);
    assert_eq!(metrics.height, 20.0);
    assert_eq!(metrics.baseline, metrics.height);
}

#[test]
fn hidden_inline_image_does_not_create_atomic_metrics() {
    let node = HtmlDocumentNode::Element {
        node_id: 2,
        tag: "img".to_owned(),
        attributes: vec![
            (
                "src".to_owned(),
                "data:image/gif;base64,R0lGODlhAQABAIAAAAAAAP///ywAAAAAAQABAAACAUwAOw==".to_owned(),
            ),
            ("style".to_owned(), "display:none".to_owned()),
        ],
        children: vec![],
    };

    assert!(inline_box_metrics(&node, &CssStyle::browser_default(), 100.0).is_none());
}
