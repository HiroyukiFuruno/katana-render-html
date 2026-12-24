use super::{CssStyle, HtmlDocumentNode, InlineMeasurement, inline_box_metrics};

const IMAGE_SOURCE: &str = "data:image/gif;base64,R0lGODlhAQABAIAAAAAAAP///ywAAAAAAQABAAACAUwAOw==";

fn image_node(style: &str) -> HtmlDocumentNode {
    HtmlDocumentNode::Element {
        node_id: 1,
        tag: "img".to_owned(),
        attributes: vec![
            ("src".to_owned(), IMAGE_SOURCE.to_owned()),
            (
                "style".to_owned(),
                format!("display:inline-block;width:20px;{style}"),
            ),
        ],
        children: vec![],
    }
}

#[test]
fn hidden_inline_image_does_not_create_atomic_metrics() {
    let node = image_node("display:none");
    assert!(inline_box_metrics(&node, &CssStyle::browser_default(), 100.0).is_none());
}

#[test]
fn inline_gif_produces_atomic_metrics_from_real_image_input() {
    let inherited = CssStyle::browser_default();
    for position in ["", "position:relative"] {
        let node = image_node(position);
        let metrics = inline_box_metrics(&node, &inherited, 100.0)
            .expect("static and relative images should remain in the line");

        assert_eq!(metrics.width, 20.0, "{position}");
        assert_eq!(metrics.height, 20.0, "{position}");
        assert_eq!(metrics.baseline, 20.0, "{position}");
        assert_eq!(
            InlineMeasurement::node_width(&node, &inherited, 100.0),
            Some(20.0)
        );
    }
}

#[test]
fn absolutely_positioned_inline_images_are_excluded_from_line_metrics() {
    let inherited = CssStyle::browser_default();
    for position in ["position:absolute", "position:fixed"] {
        let node = image_node(position);

        assert!(
            inline_box_metrics(&node, &inherited, 100.0).is_none(),
            "{position} image must not contribute atomic line metrics"
        );
        assert_eq!(
            InlineMeasurement::node_width(&node, &inherited, 100.0),
            Some(0.0),
            "{position} image must not contribute inline width"
        );
    }
}
