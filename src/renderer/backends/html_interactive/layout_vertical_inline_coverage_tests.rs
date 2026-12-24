use super::{CssStyle, HtmlDocumentNode, InlineEvent, VerticalInlinePlan};

#[test]
fn vertical_child_reserves_its_own_column_without_stretching_an_auto_height_parent() {
    let style = CssStyle::from_element(
        "div",
        &[(
            "style".into(),
            "writing-mode:vertical-lr;font-size:16px;line-height:20px".into(),
        )],
        &CssStyle::browser_default(),
    );
    let paragraph = |node_id, constraints: &str| HtmlDocumentNode::Element {
        node_id,
        tag: "p".into(),
        attributes: vec![("style".into(), format!("margin:0;{constraints}"))],
        children: vec![HtmlDocumentNode::Text("漢".into())],
    };
    let nodes = [
        paragraph(1, "min-width:40px;overflow:hidden"),
        paragraph(2, "width:25%;max-height:30px"),
    ];
    let auto = VerticalInlinePlan::for_container(&nodes, &style, 100.0, 120.0, false);
    assert_eq!(auto.height(), 16.0);
    assert_eq!(auto.width(), 70.0);
    let InlineEvent::ChildBox {
        index,
        containing_width,
        center_offset,
        ..
    } = auto.events[1]
    else {
        panic!("a percentage width requires a separate column");
    };
    assert_eq!((index, containing_width, center_offset), (1, 120.0, 15.0));
    let fixed = VerticalInlinePlan::for_container(&nodes[1..], &style, 100.0, 120.0, true);
    assert_eq!(fixed.height(), 30.0);
}

#[test]
fn space_after_unicode_line_separator_keeps_advance_without_empty_text() {
    const INLINE_LIMIT: f32 = 200.0;
    let style = CssStyle::from_element(
        "div",
        &[(
            "style".into(),
            "writing-mode:vertical-rl;text-orientation:upright".into(),
        )],
        &CssStyle::browser_default(),
    );
    let plan = |text: &str| {
        VerticalInlinePlan::new(&[HtmlDocumentNode::Text(text.into())], &style, INLINE_LIMIT)
    };
    let spaced = plan("A\u{2028} B");
    let adjacent = plan("A\u{2028}B");
    assert!(spaced.height() > adjacent.height());
    assert!(spaced.events.iter().all(|event| match event {
        InlineEvent::Text { text, .. } => !text.trim_matches(' ').is_empty(),
        _ => true,
    }));
}

#[test]
fn trailing_collapsed_whitespace_is_pending_without_creating_a_fragment() {
    let style = CssStyle::from_element(
        "div",
        &[("style".into(), "writing-mode:vertical-rl".into())],
        &CssStyle::browser_default(),
    );
    let nodes = [HtmlDocumentNode::Element {
        node_id: 1,
        tag: "span".into(),
        attributes: Vec::new(),
        children: vec![HtmlDocumentNode::Text("A  ".into())],
    }];
    let plan = VerticalInlinePlan::new(&nodes, &style, 200.0);

    let text: String = plan
        .events
        .iter()
        .filter_map(|event| match event {
            InlineEvent::Text { text, .. } => Some(text.as_str()),
            _ => None,
        })
        .collect();
    assert_eq!(text, "A");
    assert!(plan.pending_space.is_some());
}

#[test]
fn nowrap_pending_space_does_not_trigger_a_column_break() {
    let style = CssStyle::from_element(
        "div",
        &[(
            "style".into(),
            "writing-mode:vertical-rl;white-space:nowrap".into(),
        )],
        &CssStyle::browser_default(),
    );
    let nodes = [HtmlDocumentNode::Element {
        node_id: 2,
        tag: "span".into(),
        attributes: Vec::new(),
        children: vec![
            HtmlDocumentNode::Text("A ".into()),
            HtmlDocumentNode::Text("B".into()),
        ],
    }];
    let plan = VerticalInlinePlan::new(&nodes, &style, 1.0);

    let columns: Vec<_> = plan
        .events
        .iter()
        .filter_map(|event| match event {
            InlineEvent::Text { item, .. } => Some(item.column),
            _ => None,
        })
        .collect();
    assert_eq!(columns, vec![0, 0]);
}
