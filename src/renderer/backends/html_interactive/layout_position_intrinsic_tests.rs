use super::super::HtmlInteractiveSession;
use super::super::tests::support::element_box;
use crate::renderer::backends::html_browser::{
    HtmlBrowserInput, HtmlBrowserSource, HtmlBrowserViewport,
};
use crate::renderer::backends::html_interactive::types::ElementBox;

const VIEWPORT_WIDTH: u32 = 320;
const VIEWPORT_HEIGHT: u32 = 240;
const RGBA_CHANNEL_COUNT: usize = 4;
const TARGET_BACKGROUND: [u8; RGBA_CHANNEL_COUNT] = [18, 52, 86, 255];
const BACKGROUND_WHITE: [u8; RGBA_CHANNEL_COUNT] = [255; RGBA_CHANNEL_COUNT];

#[path = "layout_position_intrinsic_assertions.rs"]
mod assertions;
#[path = "layout_position_intrinsic_auto_margin_tests.rs"]
mod auto_margin_tests;
#[path = "layout_position_intrinsic_fixed_fixtures.rs"]
mod fixed_fixtures;
#[path = "layout_position_intrinsic_limits_tests.rs"]
mod limit_tests;
#[path = "layout_position_intrinsic_limits_fixtures.rs"]
mod limits_fixtures;
#[path = "layout_position_intrinsic_percent_height_tests.rs"]
mod percent_height_tests;
#[path = "layout_position_intrinsic_percent_padding_tests.rs"]
mod percent_padding_tests;
#[path = "layout_position_intrinsic_positioned_flow_tests.rs"]
mod positioned_flow_tests;
#[path = "layout_position_intrinsic_relative_fixtures.rs"]
mod relative_fixtures;

use assertions::*;
use fixed_fixtures::*;
use limits_fixtures::*;
use relative_fixtures::*;

#[test]
fn positioned_auto_width_uses_chrome_measured_width_x_and_bottom() -> Result<(), String> {
    let mut session = start(PADDED_ABSOLUTE_DOCUMENT)?;
    let target = target_box(&mut session)?;

    assert_close(target.x, 144.671_88, "target x");
    assert_close(target.width, 65.328_125, "target width");
    assert_close(target.y, 94.0, "target y");
    assert_close(target.height, 16.0, "target height");
    assert_close(target.y + target.height, 110.0, "target bottom");

    // 左下の検査点は先頭の l の縁と重なる。文字を残したまま透明にして背景だけを検査する。
    let background = start(&format!(
        "{PADDED_ABSOLUTE_DOCUMENT}<style>#target {{ color: transparent }}</style>"
    ))?;
    let x = target.x + 1.0;
    let y = target.y + target.height;
    assert_target_pixel(&background, x, y - 2.0)?;
    assert_target_pixel(&background, x, y - 1.0)?;
    assert_pixel_color(&background, x, y, BACKGROUND_WHITE)?;

    // 文字を含む実描画は Chrome で測った矩形を直接指定した場合と全画素で比較する。
    let fixed = start(&format!(
        "{PADDED_ABSOLUTE_DOCUMENT}<style>#target {{ width: 65.328125px; top: 94px; \
         left: 144.671875px; right: auto; bottom: auto }}</style>"
    ))?;
    let actual = session.latest_frame().ok_or("missing positioned frame")?;
    let expected = fixed.latest_frame().ok_or("missing fixed frame")?;
    let blank = background
        .latest_frame()
        .ok_or("missing background frame")?;
    assert!(actual.pixels != blank.pixels, "positioned text is missing");
    assert!(actual.pixels == expected.pixels, "positioned paint differs");
    Ok(())
}

#[test]
fn transformed_fixed_auto_width_uses_its_containing_block_after_scroll() -> Result<(), String> {
    let mut session = start(TRANSFORMED_FIXED_DOCUMENT)?;
    let target = target_box(&mut session)?;

    assert_close(target.x, 124.671_875, "transformed fixed x");
    assert_close(target.y, 220.0, "transformed fixed y");
    assert_close(target.height, 20.0, "transformed fixed height");
    assert_close(target.width, 65.328_125, "transformed fixed width");
    session
        .dispatch_input(HtmlBrowserInput::Scroll {
            delta_x: 0.0,
            delta_y: 100.0,
        })
        .map_err(|error| error.to_string())?;
    assert_close(
        session
            .latest_frame()
            .ok_or("missing scrolled frame")?
            .scroll_y,
        100.0,
        "scroll y",
    );
    assert_target_pixel(
        &session,
        target.x + 1.0,
        target.y - 100.0 + target.height - 2.0,
    )
}

#[test]
fn positioned_percent_edges_project_through_used_border_box() -> Result<(), String> {
    let mut session = start(PERCENT_ABSOLUTE_DOCUMENT)?;
    let target = target_box(&mut session)?;

    /* WHY: 明示した16px行高で、%余白を含む矩形を確認する。 */
    assert_close(target.x, 33.0, "target x");
    assert_close(target.y, 23.0, "target y");
    assert_close(target.width, 87.328_125, "target width");
    assert_close(target.height, 38.0, "target height");
    assert_close(target.y + target.height, 61.0, "target bottom");
    assert_target_pixel(&session, target.x + 1.0, target.y + target.height - 2.0)
}

#[test]
fn border_box_auto_height_uses_resolved_percentage_edges() -> Result<(), String> {
    let mut session = start(BORDER_BOX_PERCENT_ABSOLUTE_DOCUMENT)?;
    let target = target_box(&mut session)?;

    /* WHY: 明示した16px行高で、border-boxの%余白と下端を確認する。 */
    assert_close(target.x, 91.671_875, "target x");
    assert_close(target.y, 51.0, "target y");
    assert_close(target.width, 95.328_125, "target width");
    assert_close(target.height, 46.0, "target height");
    assert_close(target.y + target.height, 97.0, "target bottom");
    assert_target_pixel(&session, target.x + 5.0, target.y + target.height - 5.0)
}

#[test]
fn positioned_opposing_percentage_insets_keep_taffy_stretch_size() -> Result<(), String> {
    let mut session = start(OPPOSING_PERCENT_ABSOLUTE_DOCUMENT)?;
    let target = target_box(&mut session)?;

    /* WHY: Chromeの両辺% inset stretch矩形は(22, 12, 154, 84)である。 */
    assert_close(target.x, 22.0, "target x");
    assert_close(target.y, 12.0, "target y");
    assert_close(target.width, 154.0, "target width");
    assert_close(target.height, 84.0, "target height");
    assert_close(target.y + target.height, 96.0, "target bottom");
    assert_target_pixel(&session, target.x + 1.0, target.y + target.height - 2.0)
}

#[test]
fn transformed_fixed_opposing_insets_stretch_after_scroll() -> Result<(), String> {
    let mut session = start(OPPOSING_INSET_TRANSFORMED_FIXED_DOCUMENT)?;
    let target = target_box(&mut session)?;

    /* WHY: Chromeのpx/%混在stretch矩形は(20, 160, 160, 70)である。 */
    assert_close(target.x, 20.0, "target x");
    assert_close(target.y, 160.0, "target y");
    assert_close(target.width, 160.0, "target width");
    assert_close(target.height, 70.0, "target height");
    assert_close(target.y + target.height, 230.0, "target bottom");
    assert_target_after_scroll(&mut session, &target)
}
#[test]
fn transformed_fixed_percent_edges_keep_the_taffy_position_after_scroll() -> Result<(), String> {
    let mut session = start(PERCENT_TRANSFORMED_FIXED_DOCUMENT)?;
    let target = target_box(&mut session)?;

    /* WHY: Chromeの矩形は(84.671875, 190, 85.328125, 40)である。 */
    assert_close(target.x, 84.671_875, "target x");
    assert_close(target.y, 190.0, "target y");
    assert_close(target.width, 85.328_125, "target width");
    assert_close(target.height, 40.0, "target height");
    assert_close(target.y + target.height, 230.0, "target bottom");
    assert_target_after_scroll(&mut session, &target)
}

// 上記の欧文幅を使う位置検査と、言語による初期書体の選択を別々に確かめる。
#[cfg(target_os = "macos")]
#[test]
fn positioned_text_follows_the_japanese_initial_face() -> Result<(), String> {
    let source = PADDED_ABSOLUTE_DOCUMENT.replace("font-family: 'Times New Roman';", "");
    let mut session = start(&format!("<html lang=ja>{source}</html>"))?;
    let target = target_box(&mut session)?;
    assert_close(target.x, 131.265_63, "Japanese target x");
    assert_close(target.width, 78.734_375, "Japanese target width");
    assert_close(target.x + target.width, 210.0, "Japanese right edge");
    Ok(())
}
