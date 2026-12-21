use super::support::{TestResult, frame_contains_rgb, start, start_with_viewport, to_string};
use crate::renderer::backends::html_browser::{
    HTML_BROWSER_MAX_SOURCE_BYTES, HtmlBrowserError, HtmlBrowserFrame, HtmlBrowserSource,
    HtmlBrowserViewport,
};
use crate::renderer::backends::html_document::HtmlDocumentNode;

#[path = "rendering_multicolumn_width_tests.rs"]
mod multicolumn_width_tests;

use shared_support::element_box_for_id;

macro_rules! two_card_document {
    ($main_style:literal, $card_style:literal) => {
        concat!(
            "<style>\nmain { ",
            $main_style,
            " }\n.card { ",
            $card_style,
            " }\n#first { background: #ef4444; }\n#second { background: #3b82f6; }\n</style>\n",
            "<main><section id=first class=card>First</section><section id=second class=card>Second</section></main>"
        )
    };
}

mod border;
mod box_model;
mod cascade;
mod columns_table;
mod details;
mod document_lifecycle;
mod flex_alignment;
mod flex_constraints;
mod flex_sizing;
mod generated_content_and_transforms;
mod grid_tracks;
mod hidden_items;
mod inline_flow;
mod inline_links;
mod input_controls;
mod list_geometry;
mod list_layout;
mod navigation;
mod paint_styles;
mod shared_support;
mod slides;
mod svg_helpers;
mod viewport;
mod wrapping;
