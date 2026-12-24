use katana_render_runtime::{HtmlBrowserSource, HtmlBrowserViewport, HtmlRuntime};

const VIEWPORT_WIDTH: u32 = 180;
const VIEWPORT_HEIGHT: u32 = 180;

fn viewport() -> Result<HtmlBrowserViewport, Box<dyn std::error::Error>> {
    Ok(HtmlBrowserViewport::new(
        VIEWPORT_WIDTH,
        VIEWPORT_HEIGHT,
        1.0,
    )?)
}

fn open_alignment(
    alignment: &str,
    padding: &str,
) -> Result<katana_render_runtime::HtmlBrowserSession, Box<dyn std::error::Error>> {
    let html = format!(
        "{padding}<body style='margin:0'><table style='border-collapse:collapse;width:120px'><tr><td style='border:1px solid #246;vertical-align:{alignment}'><div style='width:24px;height:20px;background:#ff0000'></div></td><td><div style='height:100px'></div></td></tr></table>"
    );
    Ok(HtmlRuntime.open(
        HtmlBrowserSource::new(html, "https://example.test/table-vertical-align.html")?,
        viewport()?,
    )?)
}

fn open_group_alignment(
    padding: &str,
    group: &str,
    row: &str,
    cell: &str,
) -> Result<katana_render_runtime::HtmlBrowserSession, Box<dyn std::error::Error>> {
    let html = format!(
        "{padding}<body style='margin:0'><table style='border-collapse:collapse;width:120px'><tbody style='{group}'><tr style='{row}'><td style='border:1px solid #246;{cell}'><div style='width:24px;height:20px;background:#ff0000'></div></td><td><div style='height:100px'></div></td></tr></tbody></table>"
    );
    Ok(HtmlRuntime.open(
        HtmlBrowserSource::new(html, "https://example.test/table-vertical-align-group.html")?,
        viewport()?,
    )?)
}

fn colored_bounds(frame: &katana_render_runtime::HtmlBrowserFrame) -> Option<(u32, u32, u32, u32)> {
    let width = frame.viewport.width as usize;
    let height = frame.viewport.height as usize;
    let mut min_x = width;
    let mut min_y = height;
    let mut max_x = 0;
    let mut max_y = 0;
    let mut found = false;
    for (index, pixel) in frame.pixels.as_chunks::<4>().0.iter().enumerate() {
        if pixel[..3] != [255, 0, 0] {
            continue;
        }
        let x = index % width;
        let y = index / width;
        min_x = min_x.min(x);
        min_y = min_y.min(y);
        max_x = max_x.max(x);
        max_y = max_y.max(y);
        found = true;
    }
    found.then_some((min_x as u32, min_y as u32, max_x as u32, max_y as u32))
}

const ZERO_PADDING: &str = "<style>td { padding: 0 }</style>";

#[test]
fn public_table_vertical_alignments_place_colored_cell_content_by_actual_bounds()
-> Result<(), Box<dyn std::error::Error>> {
    for (padding, inset) in [("", 2), (ZERO_PADDING, 1)] {
        for (alignment, offset) in [("top", 0), ("middle", 40), ("bottom", 79)] {
            let session = open_alignment(alignment, padding)?;
            assert_child_bounds(&session, inset, offset)?;
        }
    }
    Ok(())
}

#[test]
fn public_table_vertical_alignment_cascades_group_row_and_cell_styles()
-> Result<(), Box<dyn std::error::Error>> {
    for (padding, inset) in [("", 2), (ZERO_PADDING, 1)] {
        for (row, cell, offset) in [
            ("", "", 0),
            ("vertical-align:bottom", "", 79),
            ("", "vertical-align:middle", 40),
        ] {
            let session = open_group_alignment(padding, "vertical-align:top", row, cell)?;
            assert_child_bounds(&session, inset, offset)?;
        }
    }
    Ok(())
}

fn assert_child_bounds(
    session: &katana_render_runtime::HtmlBrowserSession,
    inset: u32,
    offset: u32,
) -> Result<(), Box<dyn std::error::Error>> {
    let frame = session.latest_frame().ok_or("table frame missing")?;
    let bounds = colored_bounds(frame).ok_or("colored child missing")?;
    // 1pxの境界線に既定のセル余白が加わる。中央は半画素の位置から塗り始める。
    let y = inset + offset;
    assert_eq!(bounds, (inset, y, inset + 23, y + 19));
    Ok(())
}
