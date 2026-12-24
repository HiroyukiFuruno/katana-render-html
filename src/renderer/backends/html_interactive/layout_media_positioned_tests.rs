use super::test_support::{TestResult, capture_frame_pixels, solid_png};

const WIDTH: u32 = 260;
const HEIGHT: u32 = 150;
const COLOR: [u8; 4] = [37, 139, 81, 255];

fn frame(align: &str, image: &str) -> TestResult<Vec<u8>> {
    let html = format!(
        r#"<style>body{{margin:0}} div{{width:120px;font:18px sans-serif;text-align:{align}}}</style>
           <div>{image}One two three four<br>line</div>"#
    );
    capture_frame_pixels(&html, "https://example.test/flow", WIDTH, HEIGHT)
}

#[test]
fn positioned_image_is_painted_without_changing_text_flow() -> TestResult {
    let src = solid_png(100, COLOR)?;
    for align in ["left", "center", "right"] {
        let without = frame(align, "")?;
        for position in ["absolute", "fixed"] {
            let image = format!(
                r#"<img style="position:{position};top:20px;left:145px;width:100px;height:100px" src="data:image/png;base64,{src}">"#
            );
            let painted = frame(align, &image)?;
            assert_eq!(painted.len(), (WIDTH * HEIGHT * 4) as usize);
            assert_eq!(painted.len(), without.len());
            for (index, pixel) in painted.as_chunks::<4>().0.iter().enumerate() {
                let (x, y) = (index % WIDTH as usize, index / WIDTH as usize);
                let expected = if (145..245).contains(&x) && (20..120).contains(&y) {
                    &COLOR
                } else {
                    &without.as_chunks::<4>().0[index]
                };
                assert_eq!(pixel, expected, "{align} {position} at {x},{y}");
            }
        }
    }
    Ok(())
}
