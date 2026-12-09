mod error;
mod frame;
mod runtime;
mod scroll_metrics;
mod session;
mod source;

#[cfg(test)]
#[path = "composite_mask_boundary_tests.rs"]
mod composite_mask_boundary_tests;

#[cfg(all(test, target_os = "macos"))]
#[path = "svg_rasterize_html_font_admission_tests.rs"]
mod svg_rasterize_html_font_admission_tests;

#[cfg(all(test, target_os = "macos"))]
#[path = "svg_rasterize_html_font_public_route_tests.rs"]
mod svg_rasterize_html_font_public_route_tests;

pub use error::HtmlBrowserError;
pub use frame::{
    HtmlBrowserFrame, HtmlBrowserOverflowPolicy, HtmlBrowserPixelFormat, HtmlBrowserScrollMetrics,
};
pub use runtime::{HtmlRuntime, HtmlRuntimeSession};
pub use session::{HtmlBrowserSession, HtmlBrowserSessionState};
pub use source::{
    HTML_BROWSER_MAX_SOURCE_BYTES, HtmlBrowserInput, HtmlBrowserNavigation,
    HtmlBrowserNavigationEvent, HtmlBrowserOrigin, HtmlBrowserSource, HtmlBrowserViewport,
};
#[cfg(all(test, target_os = "macos"))]
#[path = "svg_rasterize_html_font_generic_sans_interaction.rs"]
mod generic_sans_interaction;
