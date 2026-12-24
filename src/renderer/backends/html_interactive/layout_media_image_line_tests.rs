use super::test_support::solid_png;
use crate::renderer::backends::html_interactive::tests::support::{
    element_box, start_with_viewport,
};

const VIEWPORT_WIDTH: u32 = 160;
const VIEWPORT_HEIGHT: u32 = 320;
const PLANNED_LINE_HEIGHT: f32 = 100.0;
const POSITION_EPSILON: f32 = 1.0;

#[test]
fn image_only_line_consumes_the_planned_line_height_in_a_real_frame() -> Result<(), String> {
    let source = image_source()?;
    let html = document(&format!(
        r#"<img id="image" src="{source}" style="width:12px;height:12px">"#
    ));
    let mut session = start_with_viewport(&html, VIEWPORT_WIDTH, VIEWPORT_HEIGHT)?;
    assert_real_image_frame(&session)?;

    let image = element_box(&mut session, "image")?;
    let after = element_box(&mut session, "after")?;
    assert!(
        (after.y - PLANNED_LINE_HEIGHT).abs() < POSITION_EPSILON,
        "following block started at {} before the planned line height",
        after.y
    );
    assert!(image.y + image.height <= after.y + POSITION_EPSILON);
    Ok(())
}

#[test]
fn wrapped_image_lines_each_consume_the_planned_line_height_in_a_real_frame() -> Result<(), String>
{
    let source = image_source()?;
    let html = document(&format!(
        r#"<img id="first" src="{source}" style="width:12px;height:12px"><img id="second" src="{source}" style="width:12px;height:12px">"#
    ));
    let mut session = start_with_viewport(&html, VIEWPORT_WIDTH, VIEWPORT_HEIGHT)?;
    assert_real_image_frame(&session)?;

    let first = element_box(&mut session, "first")?;
    let second = element_box(&mut session, "second")?;
    let after = element_box(&mut session, "after")?;
    assert!(
        (second.y - first.y - PLANNED_LINE_HEIGHT).abs() < POSITION_EPSILON,
        "wrapped image line advanced by only {}",
        second.y - first.y
    );
    assert!(
        (after.y - PLANNED_LINE_HEIGHT * 2.0).abs() < POSITION_EPSILON,
        "following block started at {} before both planned lines",
        after.y
    );
    Ok(())
}

#[test]
fn image_taller_than_the_parent_line_preserves_its_real_bottom() -> Result<(), String> {
    let source = image_source()?;
    let html = document(&format!(
        r#"<img id="image" src="{source}" style="width:12px;height:120px">"#
    ));
    let mut session = start_with_viewport(&html, VIEWPORT_WIDTH, VIEWPORT_HEIGHT)?;
    assert_real_image_frame(&session)?;

    let image = element_box(&mut session, "image")?;
    let after = element_box(&mut session, "after")?;
    assert!(after.y >= image.y + image.height - POSITION_EPSILON);
    assert!(after.y >= 120.0 - POSITION_EPSILON);
    Ok(())
}

fn document(inline_content: &str) -> String {
    format!(
        "<style>html,body{{margin:0}}#line{{width:20px;line-height:{PLANNED_LINE_HEIGHT}px;font-size:16px}}</style><div id=line>{inline_content}</div><div id=after style='height:1px;background:#123456'></div>"
    )
}

fn image_source() -> Result<String, String> {
    solid_png(12, [255, 0, 0, 255])
        .map(|png| format!("data:image/png;base64,{png}"))
        .map_err(|error| error.to_string())
}

fn assert_real_image_frame(
    session: &crate::renderer::backends::html_interactive::HtmlInteractiveSession,
) -> Result<(), String> {
    let frame = session
        .latest_frame()
        .ok_or_else(|| "missing image line frame".to_string())?;
    let has_red_pixel = frame.pixels.as_chunks::<4>().0.contains(&[255, 0, 0, 255]);
    if has_red_pixel {
        Ok(())
    } else {
        Err("real frame did not contain the inline image".to_string())
    }
}
