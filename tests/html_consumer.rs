extern crate katana_render_html as katana_render_runtime;

#[path = "html_dom_coverage.rs"]
mod html_dom_coverage;

#[path = "html_public_consumer_tests.rs"]
mod html_public_consumer_tests;

#[path = "html_public_layout.rs"]
mod html_public_layout;

#[path = "html_table_vertical_alignment.rs"]
mod html_table_vertical_alignment;

mod html_block_overflow;

#[path = "taffy_position_bridge.rs"]
mod taffy_position_bridge;
