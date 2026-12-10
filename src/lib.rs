//! 独立HTML renderer候補。
//!
//! HTML DOM/CSS/V8 runtimeの実装と既存fixture/testを保持し、SVG rasterizeと
//! resource bytesは共通候補、V8とbridgeは専用crateへ接続する。

extern crate self as markup5ever_rcdom;
extern crate self as resvg;

pub(crate) use katana_js_runtime::private_v8;
pub use katana_svg_engine::{render, render_node, tiny_skia, usvg};

pub mod html_dom;
pub mod markdown;
pub mod renderer;

pub(crate) mod css_parser_shared;
pub mod resource_bytes;
#[cfg(test)]
mod system;
#[cfg(test)]
use katana_render_support::test_support::test_verdict;
#[cfg(all(test, any(target_os = "linux", target_os = "macos")))]
#[path = "renderer/backends/html_browser/font_frame_css_equivalence_tests.rs"]
mod font_frame_css_equivalence_tests;
#[cfg(all(test, any(target_os = "linux", target_os = "macos")))]
#[path = "renderer/backends/html_browser/font_frame_probe_normal_lane_tests.rs"]
mod font_frame_probe_normal_lane_tests;
pub(crate) mod v8_script;

pub use html_dom::{Handle, Node, NodeData, RcDom, SerializableHandle, WeakHandle};
pub use renderer::backends::{
    HTML_BROWSER_MAX_SOURCE_BYTES, HtmlArtifactError, HtmlArtifactProvenance, HtmlArtifactStore,
    HtmlBrowserError, HtmlBrowserFrame, HtmlBrowserInput, HtmlBrowserNavigation,
    HtmlBrowserNavigationEvent, HtmlBrowserOrigin, HtmlBrowserOverflowPolicy,
    HtmlBrowserPixelFormat, HtmlBrowserScrollMetrics, HtmlBrowserSession, HtmlBrowserSessionState,
    HtmlBrowserSource, HtmlBrowserViewport, HtmlFrameArtifact, HtmlRenderInput, HtmlRenderOutput,
    HtmlRenderer, HtmlRuntime, HtmlRuntimeError, HtmlRuntimeSession, StaticHtmlFragmentRenderer,
};
