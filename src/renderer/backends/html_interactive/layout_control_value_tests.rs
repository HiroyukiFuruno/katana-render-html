use crate::renderer::backends::html_browser::HtmlBrowserViewport;
use crate::renderer::backends::html_document::HtmlDocumentNode;
use crate::renderer::backends::html_interactive::constants::SELECT_HEIGHT;
use crate::renderer::backends::html_interactive::layout::HtmlLayoutRenderer;
use crate::renderer::backends::html_interactive::types::LayoutResult;
use std::collections::HashMap;

const SELECT_TEST_VIEWPORT_WIDTH: u32 = 320;
const SELECT_TEST_VIEWPORT_HEIGHT: u32 = 240;

#[test]
fn input_layout_uses_attribute_value_when_session_seed_is_absent() -> Result<(), String> {
    let nodes = vec![HtmlDocumentNode::Element {
        node_id: 1,
        tag: "input".to_string(),
        attributes: vec![("value".to_string(), "fallback value".to_string())],
        children: Vec::new(),
    }];
    let viewport = HtmlBrowserViewport {
        width: 320,
        height: 240,
        device_scale_factor: 1.0,
    };
    let layout = HtmlLayoutRenderer::render(&nodes, viewport, 0.0, &HashMap::new(), None)?;

    assert!(layout.svg.contains("fallback value"));
    Ok(())
}

#[test]
fn select_layout_paints_one_closed_control_with_selected_option() -> Result<(), String> {
    let layout = render_select_layout()?;
    assert!(layout.svg.contains("標準"));
    assert!(!layout.svg.contains("未選択標準"));
    assert_default_select_box_height(&layout)
}

fn render_select_layout() -> Result<LayoutResult, String> {
    let option = |selected: bool, text: &str| HtmlDocumentNode::Element {
        node_id: 2,
        tag: "option".to_string(),
        attributes: if selected {
            vec![("selected".to_string(), "".to_string())]
        } else {
            Vec::new()
        },
        children: vec![HtmlDocumentNode::Text(text.to_string())],
    };
    let nodes = vec![HtmlDocumentNode::Element {
        node_id: 1,
        tag: "select".to_string(),
        attributes: Vec::new(),
        children: vec![option(false, "未選択"), option(true, "標準")],
    }];
    let viewport = HtmlBrowserViewport {
        width: SELECT_TEST_VIEWPORT_WIDTH,
        height: SELECT_TEST_VIEWPORT_HEIGHT,
        device_scale_factor: 1.0,
    };
    HtmlLayoutRenderer::render(&nodes, viewport, 0.0, &HashMap::new(), None)
}

fn assert_default_select_box_height(layout: &LayoutResult) -> Result<(), String> {
    let select = layout
        .element_boxes
        .iter()
        .find(|element| element.node_id == 1)
        .ok_or("select element box is missing")?;
    assert_eq!(select.height, SELECT_HEIGHT);
    Ok(())
}
