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

fn ink_columns(mode: &str, overflow: &str, width: usize) -> TestResult<Vec<usize>> {
    let html = format!(
        r#"<!doctype html><meta charset="utf-8">
        <body style="margin:32px"><div style="writing-mode:{mode};height:100px"><p
        style="margin:0;width:{width}px;overflow:{overflow}">漢字</p></div></body>"#
    );
    let source = HtmlBrowserSource::new(html, "https://example.test/block-overflow")?;
    let mut session = HtmlRuntime.open(source, HtmlBrowserViewport::new(160, 180, 1.0)?)?;
    let frame = session.latest_frame().ok_or("missing first frame")?;
    let columns = ink_indices(&frame.pixels)
        .map(|index| index % 160)
        .collect();
    session.close()?;
    Ok(columns)
}

#[test]
fn child_clips_only_its_own_overflow_in_each_writing_mode() -> TestResult {
    for mode in ["vertical-rl", "vertical-lr", "horizontal-tb"] {
        let visible = ink_columns(mode, "visible", 10)?;
        let clipped = ink_columns(mode, "hidden", 10)?;
        assert!(!clipped.is_empty(), "{mode} lost the entire text");
        assert!(clipped.iter().all(|x| (32..42).contains(x)), "{mode}");
        assert!(visible.iter().any(|x| !(32..42).contains(x)), "{mode}");
        assert!(clipped.len() < visible.len(), "{mode}");
    }
    Ok(())
}

#[test]
fn wide_vertical_child_keeps_visible_glyphs_when_clipping_is_enabled() -> TestResult {
    for mode in ["vertical-rl", "vertical-lr"] {
        let visible = ink_columns(mode, "visible", 48)?;
        let clipped = ink_columns(mode, "hidden", 48)?;
        assert!(!visible.is_empty(), "{mode}");
        assert_eq!(clipped, visible, "{mode}");
        if mode == "vertical-rl" {
            assert!(visible.iter().all(|x| *x >= 56));
        } else {
            assert!(visible.iter().all(|x| *x < 56));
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
