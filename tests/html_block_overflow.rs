use katana_render_html::{HtmlBrowserSource, HtmlBrowserViewport, HtmlRuntime};

type TestResult<T = ()> = Result<T, Box<dyn std::error::Error>>;

fn ink_indices(rgba: &[u8]) -> impl Iterator<Item = usize> + '_ {
    let (pixels, remainder) = rgba.as_chunks::<4>();
    assert!(remainder.is_empty());
    pixels
        .iter()
        .enumerate()
        .filter(|(_, pixel)| pixel[3] != 0 && pixel[0] < 240)
        .map(|(index, _)| index)
}

const FRAME_WIDTH: usize = 160;
const LEFT: usize = 32;
const TOP: usize = 32;
const CHILD_HEIGHT: usize = 100;

fn ink_pixels(
    mode: &str,
    overflow: &str,
    width: usize,
    line_height: Option<usize>,
    inset: usize,
) -> TestResult<Vec<usize>> {
    let leading = line_height.map_or_else(String::new, |px| format!(";line-height:{px}px"));
    let html = format!(
        r#"<!doctype html><meta charset="utf-8">
        <body style="margin:{TOP}px {LEFT}px"><div style="writing-mode:{mode};height:{CHILD_HEIGHT}px"><p
        style="margin:0;width:{width}px;overflow:{overflow};padding-top:{inset}px{leading}">漢字</p></div></body>"#
    );
    let source = HtmlBrowserSource::new(html, "https://example.test/block-overflow")?;
    let mut session = HtmlRuntime.open(
        source,
        HtmlBrowserViewport::new(FRAME_WIDTH.try_into()?, 180, 1.0)?,
    )?;
    let frame = session.latest_frame().ok_or("missing first frame")?;
    let pixels = ink_indices(&frame.pixels).collect();
    session.close()?;
    Ok(pixels)
}

fn inside_column(pixel: usize, width: usize) -> bool {
    (LEFT..LEFT + width).contains(&(pixel % FRAME_WIDTH))
}

fn inside_vertical_child(pixel: usize, width: usize) -> bool {
    inside_column(pixel, width) && (TOP..TOP + CHILD_HEIGHT).contains(&(pixel / FRAME_WIDTH))
}

#[test]
fn vertical_clip_excludes_overhang_only_outside_the_padding_box() {
    for x in [70, 73] {
        assert!(!inside_vertical_child((TOP - 1) * FRAME_WIDTH + x, 48));
        assert!(inside_vertical_child(TOP * FRAME_WIDTH + x, 48));
        assert!(inside_vertical_child(
            (TOP + CHILD_HEIGHT - 1) * FRAME_WIDTH + x,
            48
        ));
        assert!(!inside_vertical_child(
            (TOP + CHILD_HEIGHT) * FRAME_WIDTH + x,
            48
        ));
    }
}

#[test]
fn child_clips_only_its_own_overflow_in_each_writing_mode() -> TestResult {
    for mode in ["vertical-rl", "vertical-lr", "horizontal-tb"] {
        let visible = ink_pixels(mode, "visible", 10, None, 0)?;
        let clipped = ink_pixels(mode, "hidden", 10, None, 0)?;
        assert!(!clipped.is_empty(), "{mode} lost the entire text");
        assert!(clipped.iter().all(|&i| inside_column(i, 10)), "{mode}");
        assert!(visible.iter().any(|&i| !inside_column(i, 10)), "{mode}");
        assert!(clipped.len() < visible.len(), "{mode}");
    }
    Ok(())
}

#[test]
fn wide_vertical_child_keeps_visible_glyphs_when_clipping_is_enabled() -> TestResult {
    for mode in ["vertical-rl", "vertical-lr"] {
        for line_height in [None, Some(24)] {
            let visible = ink_pixels(mode, "visible", 48, line_height, 0)?;
            let clipped = ink_pixels(mode, "hidden", 48, line_height, 0)?;
            assert!(!clipped.is_empty(), "{mode} lost the entire text");
            let midpoint = LEFT + 24;
            if mode == "vertical-rl" {
                assert!(visible.iter().all(|i| i % FRAME_WIDTH >= midpoint));
            } else {
                assert!(visible.iter().all(|i| i % FRAME_WIDTH < midpoint));
            }
            if line_height.is_some() {
                assert!(visible.iter().all(|&i| inside_column(i, 48)), "{mode}");
            }
            // 縦書きの行高は列間隔。どちらの行高でも字形が上端をまたぐ書体がある。
            let inside: Vec<_> = visible
                .into_iter()
                .filter(|&i| inside_vertical_child(i, 48))
                .collect();
            assert_eq!(clipped, inside, "{mode} {line_height:?}");
        }
        // 字形全体が収まる入力では枠外の除外をせず、全画素の一致も保証する。
        let visible = ink_pixels(mode, "visible", 48, Some(24), 8)?;
        let clipped = ink_pixels(mode, "hidden", 48, Some(24), 8)?;
        assert!(!visible.is_empty());
        assert!(visible.iter().all(|&i| inside_vertical_child(i, 48)));
        assert_eq!(clipped, visible, "{mode}");
    }
    Ok(())
}

#[test]
fn vertical_block_children_keep_color_order_inside_parent_clip() -> TestResult {
    for (mode, red_before_blue) in [("vertical-rl", false), ("vertical-lr", true)] {
        let html = format!(
            r#"<!doctype html><meta charset="utf-8">
            <body style="margin:0"><div style="writing-mode:{mode};width:120px;height:100px;overflow:hidden;background:white">
            <p style="margin:0;width:48px;color:red;font-size:32px;line-height:32px">赤</p>
            <p style="margin:0;width:48px;color:blue;font-size:32px;line-height:32px">青</p>
            </div></body>"#
        );
        let source = HtmlBrowserSource::new(html, "https://example.test/block-overflow-order")?;
        let mut session = HtmlRuntime.open(source, HtmlBrowserViewport::new(160, 120, 1.0)?)?;
        let frame = session.latest_frame().ok_or("missing first frame")?;
        let (pixels, remainder) = frame.pixels.as_chunks::<4>();
        assert!(remainder.is_empty());
        let mut red = Vec::new();
        let mut blue = Vec::new();
        for (index, pixel) in pixels.iter().enumerate() {
            let x = index % 160;
            let y = index / 160;
            if pixel[0] > 150 && pixel[1] < 140 && pixel[2] < 140 && pixel[3] != 0 {
                red.push((x, y));
            }
            if pixel[2] > 150 && pixel[0] < 140 && pixel[1] < 170 && pixel[3] != 0 {
                blue.push((x, y));
            }
        }
        assert!(!red.is_empty() && !blue.is_empty(), "{mode}");
        assert!(red.iter().chain(&blue).all(|(_, y)| *y < 100), "{mode}");
        let red_x = red.iter().map(|(x, _)| *x).min().ok_or("red pixels")?;
        let blue_x = blue.iter().map(|(x, _)| *x).min().ok_or("blue pixels")?;
        assert_eq!(red_x < blue_x, red_before_blue, "{mode}");
        session.close()?;
    }
    Ok(())
}

#[test]
fn vertical_siblings_resolve_percentage_margins_before_column_placement() -> TestResult {
    fn ink(mode: &str, edge: &str, length: &str) -> TestResult<Vec<usize>> {
        let html = format!(
            r#"<!doctype html><meta charset="utf-8"><body style="margin:0">
            <div style="writing-mode:{mode};width:120px;height:100px;overflow:hidden;background:white">
            <p style="margin:0;margin-{edge}:{length};width:48px">漢</p>
            <p style="margin:0;width:48px">字</p></div></body>"#
        );
        let source = HtmlBrowserSource::new(html, "https://example.test/column-margin")?;
        let mut session = HtmlRuntime.open(source, HtmlBrowserViewport::new(160, 120, 1.0)?)?;
        let frame = session.latest_frame().ok_or("missing frame")?;
        let ink = ink_indices(&frame.pixels).collect::<Vec<_>>();
        session.close()?;
        Ok(ink)
    }
    for mode in ["vertical-lr", "vertical-rl"] {
        for edge in ["left", "right"] {
            let pixels = ink(mode, edge, "12px")?;
            let percent = ink(mode, edge, "10%")?;
            assert!(!pixels.is_empty());
            assert!(pixels == percent, "{mode} margin-{edge}");
        }
    }
    Ok(())
}
