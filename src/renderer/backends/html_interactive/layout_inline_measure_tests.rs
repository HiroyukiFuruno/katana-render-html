use super::{CssStyle, HtmlDocumentNode, InlineMeasurement};
use crate::renderer::backends::html_interactive::style::CssTextAlign;
use std::collections::HashSet;

#[test]
fn border_box_auto_inline_size_keeps_padding_but_explicit_size_is_outer() {
    let inherited = CssStyle::browser_default();
    let auto = CssStyle::from_attributes(
        &[(
            "style".to_string(),
            "display:inline-block;box-sizing:border-box;padding:4px 10px".to_string(),
        )],
        &inherited,
    );
    assert_eq!(
        InlineMeasurement::content_box_width(&[], &auto, 200.0),
        20.0
    );
    let explicit = CssStyle::from_attributes(
        &[(
            "style".to_string(),
            "display:inline-block;box-sizing:border-box;padding:4px 10px;width:80px".to_string(),
        )],
        &inherited,
    );
    assert_eq!(
        InlineMeasurement::content_box_width(&[], &explicit, 200.0),
        80.0
    );
}

#[test]
fn end_aligned_inline_run_starts_after_available_space() {
    let nodes = [HtmlDocumentNode::Text("short".to_string())];
    let mut style = CssStyle::browser_default();
    style.text_align = CssTextAlign::End;

    assert!(InlineMeasurement::run_start_x(&nodes, 10.0, 200.0, &style, &HashSet::new()) > 100.0);
}

#[test]
fn justify_starts_at_origin_and_hidden_nodes_do_not_affect_centering() {
    const WIDTH: f32 = 200.0;
    const ORIGIN: f32 = 10.0;
    let visible = HtmlDocumentNode::Text("visible".to_string());
    let nodes = [
        HtmlDocumentNode::Element {
            node_id: 1,
            tag: "span".to_string(),
            attributes: vec![("style".to_string(), "display:none".to_string())],
            children: vec![HtmlDocumentNode::Text("long hidden content".to_string())],
        },
        visible.clone(),
    ];
    let mut style = CssStyle::browser_default();
    style.text_align = CssTextAlign::Justify;
    assert_eq!(
        InlineMeasurement::run_start_x(&nodes, ORIGIN, WIDTH, &style, &HashSet::new()),
        ORIGIN
    );
    style.text_align = CssTextAlign::Center;
    assert_eq!(
        InlineMeasurement::run_start_x(&nodes, ORIGIN, WIDTH, &style, &HashSet::new()),
        InlineMeasurement::run_start_x(&[visible], ORIGIN, WIDTH, &style, &HashSet::new())
    );
}

#[test]
fn start_aligned_inline_run_skips_width_and_style_measurements() {
    let nodes = [
        HtmlDocumentNode::Text("short".to_string()),
        HtmlDocumentNode::Element {
            node_id: 1,
            tag: "span".to_string(),
            attributes: Vec::new(),
            children: vec![HtmlDocumentNode::Text("inline".to_string())],
        },
    ];
    let style = CssStyle::browser_default();
    let _cache = super::super::super::text_metrics::TextMeasurementCacheScope::enter();
    let mut diagnostic =
        super::super::super::text_measurement_diagnostic::TextMeasurementDiagnosticScope::enter(
            true,
        );

    assert_eq!(
        InlineMeasurement::run_start_x(&nodes, 10.0, 200.0, &style, &HashSet::new()),
        10.0
    );
    let stats = diagnostic.finish();
    assert_eq!((stats.style_calls, stats.lookups, stats.misses), (0, 0, 0));
}

#[test]
fn center_aligned_inline_run_uses_measured_width() {
    let nodes = [HtmlDocumentNode::Text("short".to_string())];
    let mut style = CssStyle::browser_default();
    style.text_align = CssTextAlign::Center;
    let expected_width = InlineMeasurement::text_width("short", &style);

    assert_eq!(
        InlineMeasurement::run_start_x(&nodes, 10.0, 200.0, &style, &HashSet::new()),
        10.0 + (200.0 - expected_width) / 2.0
    );
}

#[test]
fn right_aligned_nested_inline_uses_first_visual_line_width() {
    let nodes = [
        plain_inline_element(
            1,
            "span",
            vec![
                HtmlDocumentNode::Text("Title".to_string()),
                plain_inline_element(2, "br", Vec::new()),
                HtmlDocumentNode::Text("long second line".to_string()),
            ],
        ),
        plain_inline_element(3, "span", vec![HtmlDocumentNode::Text("tail".to_string())]),
    ];
    let mut style = CssStyle::browser_default();
    style.text_align = CssTextAlign::End;
    let first_line = InlineMeasurement::text_width("Title", &style);
    assert_eq!(
        InlineMeasurement::run_start_x(&nodes, 10.0, 200.0, &style, &HashSet::new()),
        10.0 + (200.0 - first_line)
    );
}

fn plain_inline_element(
    node_id: u64,
    tag: &str,
    children: Vec<HtmlDocumentNode>,
) -> HtmlDocumentNode {
    HtmlDocumentNode::Element {
        node_id,
        tag: tag.to_string(),
        attributes: Vec::new(),
        children,
    }
}

#[test]
fn inline_parent_intrinsic_width_includes_descendant_padding_and_margins() -> Result<(), String> {
    let node = HtmlDocumentNode::Element {
        node_id: 1,
        tag: "li".to_string(),
        attributes: vec![("style".to_string(), "display:inline".to_string())],
        children: vec![HtmlDocumentNode::Element {
            node_id: 2,
            tag: "a".to_string(),
            attributes: vec![(
                "style".to_string(),
                "display:inline;padding:3px 7px;margin:3px".to_string(),
            )],
            children: vec![HtmlDocumentNode::Text("Active".to_string())],
        }],
    };
    let style = CssStyle::browser_default();
    let width =
        InlineMeasurement::node_width(&node, &style, 300.0).ok_or("inline width was missing")?;

    assert!(width > InlineMeasurement::text_width("Active", &style) + 15.0);
    Ok(())
}

#[test]
fn auto_text_input_reserves_its_painted_width_before_the_next_control() {
    let style = CssStyle::document_root(620.0, 900.0);
    let input = |size: &str| HtmlDocumentNode::Element {
        node_id: 1,
        tag: "input".into(),
        attributes: vec![
            ("size".into(), size.into()),
            ("style".into(), "border:2px solid; padding:1px 2px".into()),
        ],
        children: Vec::new(),
    };
    let width =
        |size| InlineMeasurement::node_width(&input(size), &style, 604.0).expect("input width");
    assert!(width("20") > width("10"));
    #[cfg(target_os = "macos")]
    assert_eq!(width("20"), 153.0);
}
