use super::shared_support::assert_target_exists;
use super::*;

#[test]
fn pseudo_content_appearance_and_rotation_render_as_css_generated_boxes() -> TestResult {
    let mut session = start(pseudo_content_and_rotation_html())?;
    assert_pseudo_content_and_rotation_has_expected_frame(
        session
            .latest_frame()
            .ok_or_else(|| "generated content frame must exist".to_string())?,
    )?;
    assert_pseudo_content_and_rotation_layout(&mut session)?;
    Ok(())
}

#[test]
fn ancestor_rotation_updates_client_rect_and_intersection_geometry() -> TestResult {
    let session = start_with_viewport(ancestor_rotation_document(), 16, 100)?;
    let snapshot = session.runtime.snapshot().map_err(to_string)?;
    assert_ancestor_rotation_geometry(&snapshot)
}

fn ancestor_rotation_document() -> &'static str {
    r#"<style>
html, body { margin: 0; }
#spacer { height: 40px; }
#ancestor { width: 100px; height: 40px; transform: rotate(90deg); }
#target { width: 20px; height: 10px; }
</style>
<div id=spacer></div><div id=ancestor><div id=target></div></div>
<script>
const target = document.getElementById("target");
new IntersectionObserver((entries) => {
  const entry = entries[0];
  const rect = entry.boundingClientRect;
  target.setAttribute("data-rect", `${rect.x}:${rect.y}:${rect.width}:${rect.height}`);
  target.setAttribute("data-intersection", `${entry.isIntersecting}:${entry.intersectionRatio}`);
}).observe(target);
</script>"#
}

fn assert_ancestor_rotation_geometry(snapshot: &str) -> TestResult {
    // 指定幅100pxの回転中心は(50, 60)で、viewport幅16pxには縮めない。
    assert!(
        snapshot.contains(r#"data-rect="60:10:10:20""#),
        "{snapshot}"
    );
    assert!(
        snapshot.contains(r#"data-intersection="false:0""#),
        "{snapshot}"
    );
    Ok(())
}

fn pseudo_content_and_rotation_html() -> &'static str {
    r#"<style>
html, body { margin: 0; }
.host { position: relative; width: 100px; height: 50px; }
.host:after { content: ''; position: absolute; left: 0; right: 0; bottom: 0; height: 10px; background: #123456; }
.toggle { position: absolute; left: 0; top: 0; width: 60px; height: 34px; appearance: none; transform: rotate(90deg); }
.toggle:before { content: '❯'; color: #e6e6e6; font-size: 22px; padding: 6px; }
.toggle:checked:before { color: #737373; }
</style>
<main class=host><input id=toggle class=toggle type=checkbox checked></main>"#
}

fn assert_pseudo_content_and_rotation_has_expected_frame(frame: &HtmlBrowserFrame) -> TestResult {
    assert!(frame_contains_rgb(frame, [18, 52, 86]));
    Ok(())
}

fn assert_pseudo_content_and_rotation_layout(
    session: &mut super::super::super::HtmlInteractiveSession,
) -> TestResult {
    assert_target_exists(session, "toggle")?;
    let layout = session.layout().map_err(to_string)?;
    assert!(layout.svg.contains('❯'), "{}", layout.svg);
    assert!(
        layout.svg.contains(r#"transform="rotate(90 "#),
        "{}",
        layout.svg
    );
    assert!(layout.svg.contains(r##"fill="#737373""##), "{}", layout.svg);
    assert!(
        !layout.svg.contains(r##"stroke="#8c959f""##),
        "{}",
        layout.svg
    );
    let node_id = session
        .runtime
        .node_for_element_id("toggle")
        .ok_or_else(|| "toggle node is missing".to_string())?
        .0;
    let element = layout
        .element_boxes
        .iter()
        .find(|element| element.node_id == node_id)
        .ok_or_else(|| "toggle layout box is missing".to_string())?;
    assert_ne!(element.transformed_corners[0], (element.x, element.y));
    Ok(())
}

#[test]
fn embedded_svg_preserves_vector_geometry_in_the_browser_frame() -> TestResult {
    let session = start(
        r##"<svg width="120" height="80" viewBox="0 0 120 80" role="img">
        <rect x="10" y="10" width="100" height="60" rx="8" fill="#e11d48"/>
        <circle cx="60" cy="40" r="18" fill="#22c55e"/>
        </svg>"##,
    )?;
    let frame = session
        .latest_frame()
        .ok_or_else(|| "embedded SVG frame must exist".to_string())?;

    assert!(frame_contains_rgb(frame, [225, 29, 72]));
    assert!(frame_contains_rgb(frame, [34, 197, 94]));
    Ok(())
}

#[test]
fn secondary_heading_levels_paint_with_their_tag_metrics() -> TestResult {
    let session = start("<h2>Section</h2><h3>Subsection</h3>")?;
    let frame = session
        .latest_frame()
        .ok_or_else(|| "heading frame must exist".to_string())?;

    assert!(
        frame
            .pixels
            .as_chunks::<4>()
            .0
            .iter()
            .any(|pixel| *pixel != [255, 255, 255, 255])
    );
    Ok(())
}
