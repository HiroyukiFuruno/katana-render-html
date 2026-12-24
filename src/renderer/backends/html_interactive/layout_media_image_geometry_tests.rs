use super::test_support::{TestResult, solid_png};
use crate::HtmlBrowserInput;
use crate::renderer::backends::html_interactive::tests::support::{
    element_box, start_with_viewport,
};

const WIDTH: u32 = 320;
const HEIGHT: u32 = 240;
const RED: [u8; 4] = [255, 0, 0, 255];

fn document(style: &str) -> TestResult<String> {
    image_after("A", style)
}

fn image_after(prefix: &str, style: &str) -> TestResult<String> {
    let png = solid_png(12, RED)?;
    Ok(format!(
        r#"<style>html,body{{margin:0}}body{{font:16px/24px sans-serif}}</style>{prefix}<span id="run"><img id="photo" src="data:image/png;base64,{png}" style="{style}"></span>"#
    ))
}

#[test]
fn natural_image_after_text_does_not_extend_the_scroll_range() -> TestResult {
    let mut session = start_with_viewport(&document("")?, WIDTH, HEIGHT)?;
    let image = element_box(&mut session, "photo")?;
    let metrics = session.latest_scroll_metrics().ok_or("metrics missing")?;
    assert!(image.x > 0.0);
    assert_eq!(
        (image.width, image.height, metrics.content_width),
        (12.0, 12.0, WIDTH as f32)
    );
    let owner = element_box(&mut session, "run")?;
    assert_eq!((owner.x, owner.width), (image.x, 12.0));
    assert_eq!(visible_image_fragments(&owner), [image.transformed_corners]);
    Ok(())
}

fn visible_image_fragments(
    owner: &crate::renderer::backends::html_interactive::types::ElementBox,
) -> Vec<[(f32, f32); 4]> {
    // 改行位置と余白の境界も幅ゼロの断片で記録される。
    owner
        .inline_fragments
        .iter()
        .filter(|part| part.transformed_axis_aligned().2 > 0.0)
        .map(|part| part.transformed_corners)
        .collect()
}

#[test]
fn image_fragment_uses_the_final_size_after_percentage_and_maximums() -> TestResult {
    for (style, width, height, left, right) in [
        ("width:12px", 12.0, 12.0, 0.0, 0.0),
        ("width:25%", 80.0, 80.0, 0.0, 0.0),
        ("width:25%;max-height:12px", 80.0, 12.0, 0.0, 0.0),
        (
            "width:50%;max-height:40px;margin:2px 4px",
            160.0,
            40.0,
            4.0,
            4.0,
        ),
        ("height:18px", 18.0, 18.0, 0.0, 0.0),
        ("width:24px;height:12px", 24.0, 12.0, 0.0, 0.0),
        (
            "max-width:8px;margin-left:4px;margin-right:3px",
            8.0,
            8.0,
            4.0,
            3.0,
        ),
    ] {
        let mut session = start_with_viewport(&document(style)?, WIDTH, HEIGHT)?;
        let image = element_box(&mut session, "photo")?;
        assert_eq!((image.width, image.height), (width, height), "{style}");
        let owner = element_box(&mut session, "run")?;
        assert_eq!(owner.width, left + width + right, "{style}");
        assert_eq!(owner.x + left, image.x, "{style}");
        assert_eq!(
            visible_image_fragments(&owner),
            [image.transformed_corners],
            "{style}"
        );
    }
    Ok(())
}

#[test]
fn half_inset_keeps_half_the_natural_image_pixels() -> TestResult {
    // 画素数の厳密比較は整数位置で行い、直前の文字のサブピクセル描画を含めない。
    let html = image_after("", "margin-left:12px;clip-path:inset(0 50% 0 0)")?;
    let session = start_with_viewport(&html, WIDTH, HEIGHT)?;
    let frame = session.latest_frame().ok_or("frame missing")?;
    let colored = frame
        .pixels
        .as_chunks::<4>()
        .0
        .iter()
        .filter(|pixel| **pixel == RED)
        .count();
    assert_eq!(colored, 6 * 12);
    Ok(())
}

#[test]
fn half_inset_after_text_uses_the_actual_image_origin() -> TestResult {
    let html = document("clip-path:inset(0 50% 0 0)")?;
    let mut session = start_with_viewport(&html, WIDTH, HEIGHT)?;
    let image = element_box(&mut session, "photo")?;
    let frame = session.latest_frame().ok_or("frame missing")?;
    let pixels = frame.pixels.as_chunks::<4>().0;
    let x = image.x.ceil() as usize;
    let y = image.y.ceil() as usize;
    for row in y + 1..y + 11 {
        let start = row * WIDTH as usize + x;
        for column in 1..5 {
            assert_eq!(pixels[start + column], RED);
            assert_ne!(pixels[start + column + 6], RED);
        }
    }
    Ok(())
}

#[test]
fn image_geometry_is_in_document_coordinates_after_scrolling() -> TestResult {
    let html = document("margin-left:4px")? + "<div style='width:600px;height:500px'></div>";
    let mut session = start_with_viewport(&html, WIDTH, HEIGHT)?;
    let before = element_box(&mut session, "photo")?;
    session.dispatch_input(HtmlBrowserInput::Scroll {
        delta_x: 4.0,
        delta_y: 5.0,
    })?;
    let metrics = session.latest_scroll_metrics().ok_or("metrics missing")?;
    assert_eq!((metrics.scroll_x, metrics.scroll_y), (4.0, 5.0));
    let after = element_box(&mut session, "photo")?;
    assert_eq!(before.transformed_corners, after.transformed_corners);
    assert_eq!((after.width, after.height), (12.0, 12.0));
    Ok(())
}
