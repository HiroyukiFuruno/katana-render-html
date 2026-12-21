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

fn ink_pixels(
    mode: &str,
    overflow: &str,
    width: usize,
    line_height: Option<usize>,
) -> TestResult<Vec<usize>> {
    let leading = line_height.map_or_else(String::new, |px| format!(";line-height:{px}px"));
    let html = format!(
        r#"<!doctype html><meta charset="utf-8">
        <body style="margin:{LEFT}px"><div style="writing-mode:{mode};height:100px"><p
        style="margin:0;width:{width}px;overflow:{overflow}{leading}">漢字</p></div></body>"#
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

fn inside_child(pixel: usize, width: usize) -> bool {
    (LEFT..LEFT + width).contains(&(pixel % FRAME_WIDTH))
}

#[test]
fn child_clips_only_its_own_overflow_in_each_writing_mode() -> TestResult {
    for mode in ["vertical-rl", "vertical-lr", "horizontal-tb"] {
        let visible = ink_pixels(mode, "visible", 10, None)?;
        let clipped = ink_pixels(mode, "hidden", 10, None)?;
        assert!(!clipped.is_empty(), "{mode} lost the entire text");
        assert!(clipped.iter().all(|&i| inside_child(i, 10)), "{mode}");
        assert!(visible.iter().any(|&i| !inside_child(i, 10)), "{mode}");
        assert!(clipped.len() < visible.len(), "{mode}");
    }
    Ok(())
}

#[test]
fn wide_vertical_child_keeps_visible_glyphs_when_clipping_is_enabled() -> TestResult {
    for mode in ["vertical-rl", "vertical-lr"] {
        for line_height in [None, Some(24)] {
            let visible = ink_pixels(mode, "visible", 48, line_height)?;
            let clipped = ink_pixels(mode, "hidden", 48, line_height)?;
            assert!(!clipped.is_empty(), "{mode} lost the entire text");
            let midpoint = LEFT + 24;
            if mode == "vertical-rl" {
                assert!(visible.iter().all(|i| i % FRAME_WIDTH >= midpoint));
            } else {
                assert!(visible.iter().all(|i| i % FRAME_WIDTH < midpoint));
            }
            // 通常の行高では書体によって字形が枠をまたぐ。枠内の全画素を縦横とも照合する。
            if line_height.is_none() {
                let inside: Vec<_> = visible
                    .into_iter()
                    .filter(|&i| inside_child(i, 48))
                    .collect();
                assert_eq!(clipped, inside, "{mode}");
            } else {
                assert!(visible.iter().all(|&i| inside_child(i, 48)), "{mode}");
                assert_eq!(clipped, visible, "{mode}");
            }
        }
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
