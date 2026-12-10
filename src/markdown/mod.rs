//! 他候補へ委譲するHTML共通境界。

#[cfg(test)]
mod chrome_font_identity_probe_tests;

pub mod diagram_js_runtime {
    pub use katana_diagram_bridge::DiagramV8Runtime;
    pub use katana_js_runtime::DiagramRuntimeScript;
}

pub mod svg_rasterize {
    pub use katana_svg_engine::markdown::svg_rasterize::*;
}
