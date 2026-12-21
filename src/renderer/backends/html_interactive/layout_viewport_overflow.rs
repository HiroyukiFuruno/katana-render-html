use super::super::html_browser::HtmlBrowserOverflowPolicy;
use super::super::html_document::HtmlDocumentNode;
use super::layout_canvas_background::CanvasBackground;
use super::style::{CssOverflowAxis, CssStyle};
use taffy::style::Display;

#[derive(Debug, Clone, Copy, PartialEq, Eq)]
pub(super) struct HtmlViewportOverflowPolicy {
    pub(super) source_node_id: Option<u64>,
    pub(super) axes: (HtmlBrowserOverflowPolicy, HtmlBrowserOverflowPolicy),
}

pub(super) struct ViewportStyles {
    pub(super) overflow: HtmlViewportOverflowPolicy,
    pub(super) background: Option<CanvasBackground>,
}

struct RootElement<'a> {
    id: u64,
    style: CssStyle,
    children: &'a [HtmlDocumentNode],
}

fn first_direct<'a>(
    nodes: &'a [HtmlDocumentNode],
    name: &str,
    skip_hidden: bool,
    parent: &CssStyle,
) -> Option<RootElement<'a>> {
    nodes.iter().find_map(|node| {
        let HtmlDocumentNode::Element {
            node_id,
            tag,
            attributes,
            children,
        } = node
        else {
            return None;
        };
        if !tag.eq_ignore_ascii_case(name) {
            return None;
        }
        let style = CssStyle::from_element(name, attributes, parent);
        (!skip_hidden || style.display != Display::None).then_some(RootElement {
            id: *node_id,
            style,
            children,
        })
    })
}

impl RootElement<'_> {
    fn background(&self) -> Option<(u64, String)> {
        let fill = self.style.background.as_deref()?.trim();
        if fill.eq_ignore_ascii_case("none")
            || fill.eq_ignore_ascii_case("transparent")
            || fill
                .parse::<svgtypes::Color>()
                .is_ok_and(|color| color.alpha == 0)
        {
            return None;
        }
        Some((self.id, fill.to_owned()))
    }
}

pub(super) fn viewport_styles(nodes: &[HtmlDocumentNode], inherited: &CssStyle) -> ViewportStyles {
    let Some(root) = first_direct(nodes, "html", false, inherited)
        .filter(|root| root.style.display != Display::None)
    else {
        return ViewportStyles {
            overflow: HtmlViewportOverflowPolicy {
                source_node_id: None,
                axes: DEFAULT_VIEWPORT_OVERFLOW,
            },
            background: None,
        };
    };
    let body = first_direct(root.children, "body", false, &root.style);
    let visible_body = body
        .as_ref()
        .filter(|body| body.style.display != Display::None);
    let next_body = if visible_body.is_none() && body.is_some() {
        first_direct(root.children, "body", true, &root.style)
    } else {
        None
    };
    let html_axes = root.style.computed_overflow_axes();
    let source = if html_axes == (CssOverflowAxis::Visible, CssOverflowAxis::Visible) {
        visible_body.or(next_body.as_ref()).unwrap_or(&root)
    } else {
        &root
    };
    // CSS Backgrounds 3 §2.11.2。背景の伝播はスクロール軸の伝播とは独立して判定する。
    ViewportStyles {
        overflow: HtmlViewportOverflowPolicy {
            source_node_id: Some(source.id),
            axes: viewport_used_axes(source.style.computed_overflow_axes()),
        },
        background: root
            .background()
            .or_else(|| visible_body.and_then(RootElement::background))
            .map(|(owner_node_id, fill)| CanvasBackground {
                root_node_id: root.id,
                owner_node_id,
                fill,
            }),
    }
}

const DEFAULT_VIEWPORT_OVERFLOW: (HtmlBrowserOverflowPolicy, HtmlBrowserOverflowPolicy) = (
    HtmlBrowserOverflowPolicy::Auto,
    HtmlBrowserOverflowPolicy::Auto,
);

fn viewport_used_axes(
    axes: (CssOverflowAxis, CssOverflowAxis),
) -> (HtmlBrowserOverflowPolicy, HtmlBrowserOverflowPolicy) {
    (viewport_used_axis(axes.0), viewport_used_axis(axes.1))
}

fn viewport_used_axis(axis: CssOverflowAxis) -> HtmlBrowserOverflowPolicy {
    match axis {
        CssOverflowAxis::Visible => HtmlBrowserOverflowPolicy::Auto,
        CssOverflowAxis::Clip => HtmlBrowserOverflowPolicy::Hidden,
        CssOverflowAxis::Hidden => HtmlBrowserOverflowPolicy::Hidden,
        CssOverflowAxis::Auto => HtmlBrowserOverflowPolicy::Auto,
        CssOverflowAxis::Scroll => HtmlBrowserOverflowPolicy::Scroll,
    }
}

#[cfg(test)]
#[path = "layout_viewport_style_tests.rs"]
mod tests;
