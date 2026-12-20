use katana_render_html::{HtmlBrowserSource, HtmlBrowserViewport, HtmlRuntime};

type TestResult<T = ()> = Result<T, Box<dyn std::error::Error>>;

fn ink_columns(mode: &str, overflow: &str, width: usize) -> TestResult<Vec<usize>> {
    let html = format!(
        r#"<!doctype html><meta charset="utf-8">
        <body style="margin:32px"><div style="writing-mode:{mode};height:100px"><p
        style="margin:0;width:{width}px;overflow:{overflow}">漢字</p></div></body>"#
    );
    let source = HtmlBrowserSource::new(html, "https://example.test/block-overflow")?;
    let mut session = HtmlRuntime.open(source, HtmlBrowserViewport::new(160, 180, 1.0)?)?;
    let frame = session.latest_frame().ok_or("missing first frame")?;
    let (pixels, remainder) = frame.pixels.as_chunks::<4>();
    assert!(remainder.is_empty());
    let columns = pixels
        .iter()
        .enumerate()
        .filter(|(_, pixel)| pixel[3] != 0 && pixel[0] < 240)
        .map(|(index, _)| index % 160)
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
