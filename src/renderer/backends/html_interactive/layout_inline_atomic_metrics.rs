use super::super::super::html_document::HtmlDocumentNode;
use super::super::style::CssStyle;
use super::InlineMeasurement;
use taffy::style::Display;

#[path = "layout_inline_control_metrics.rs"]
mod controls;
#[path = "layout_inline_text_box.rs"]
mod text_box;

pub(super) struct AtomicLineMetrics {
    pub(super) width: f32,
    pub(super) height: f32,
    pub(super) baseline: f32,
}

pub(super) fn inline_box_metrics(
    node: &HtmlDocumentNode,
    inherited: &CssStyle,
    available: f32,
) -> Option<AtomicLineMetrics> {
    if let HtmlDocumentNode::Element {
        tag, attributes, ..
    } = node
        && tag == "img"
    {
        let mut style = CssStyle::from_element(tag, attributes, inherited);
        if !style.inline_block || style.display == Display::None || style.is_out_of_flow() {
            return None;
        }
        style.resolve_margin_against_inline_size(available);
        let (width, height) =
            super::super::layout_media::inline_image_dimensions(attributes, &style, available)?;
        return Some(AtomicLineMetrics {
            width,
            height,
            baseline: height,
        });
    }
    controls::measure(node, inherited, available)
        .or_else(|| text_box::measure(node, inherited, available))
}

#[cfg(all(test, target_os = "macos"))]
mod tests {
    use super::{CssStyle, HtmlDocumentNode, InlineMeasurement, inline_box_metrics};

    const AVAILABLE_WIDTH: f32 = 200.0;

    #[test]
    fn fixed_height_flex_baselines_follow_chrome_cross_alignment() -> Result<(), String> {
        for (alignment, expected_baseline) in [("start", 13.0), ("center", 26.0), ("end", 39.0)] {
            let node = fixed_height_text_flex(alignment, "Arial");
            let metrics = inline_box_metrics(&node, &CssStyle::browser_default(), AVAILABLE_WIDTH)
                .ok_or("text inline flex must have baseline metrics")?;
            assert_eq!(metrics.height, 46.0);
            assert_eq!(metrics.baseline, expected_baseline, "{alignment}");
        }
        Ok(())
    }

    #[test]
    fn reserved_internal_font_family_falls_back_from_atomic_baseline() {
        let node = fixed_height_text_flex("center", "__krr_internal_system_ui_interface_bold_700");
        let inherited = CssStyle::browser_default();
        assert!(InlineMeasurement::node_width(&node, &inherited, AVAILABLE_WIDTH).is_some());
        assert!(inline_box_metrics(&node, &inherited, AVAILABLE_WIDTH).is_none());
    }

    fn fixed_height_text_flex(alignment: &str, family: &str) -> HtmlDocumentNode {
        HtmlDocumentNode::Element {
            node_id: 1,
            tag: "span".to_string(),
            attributes: vec![(
                "style".to_string(),
                format!(
                    "display:inline-flex;height:40px;border:1px solid;padding:2px 8px;font-family:{family};font-size:10px;line-height:14px;align-items:{alignment}"
                ),
            )],
            children: vec![HtmlDocumentNode::Text("Alpha".to_string())],
        }
    }
}

#[cfg(test)]
#[path = "layout_inline_image_metrics_tests.rs"]
mod image_tests;

#[cfg(test)]
#[path = "layout_inline_badge_tests.rs"]
mod badge_tests;
#[cfg(test)]
#[path = "layout_inline_text_box_tests.rs"]
mod text_box_tests;
