use super::test_support::{TestResult, capture_frame_pixels, solid_png};

const INK: [u8; 4] = [31, 127, 191, 255];

#[test]
fn vertical_flow_paints_inline_images_in_both_directions() -> TestResult {
    let data = solid_png(12, INK)?;
    let image = format!(r#"<img src="data:image/png;base64,{data}">"#);
    for direction in ["horizontal-tb", "vertical-rl", "vertical-lr"] {
        for content in [&image, &format!("<span>{image}</span>")] {
            let html = format!(
                r#"<div style="writing-mode:{direction};width:72px;height:72px">{content}</div>"#
            );
            let pixels = capture_frame_pixels(&html, "https://example.test/image", 96, 96)?;
            let (rgba, remainder) = pixels.as_chunks::<4>();
            assert!(remainder.is_empty());
            let painted = rgba.iter().filter(|p| **p == INK).count();
            assert_eq!(painted, 12 * 12, "{direction} {content}");
        }
    }
    Ok(())
}
