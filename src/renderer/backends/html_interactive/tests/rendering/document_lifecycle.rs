use super::*;

#[test]
fn renders_css_and_hides_document_metadata() -> TestResult {
    let session = start(metadata_document())?;
    let frame = session
        .latest_frame()
        .ok_or_else(|| "initial frame must exist".to_string())?;
    assert_eq!(frame.pixels.len(), 320 * 240 * 4);
    assert!(
        frame
            .pixels
            .as_chunks::<4>()
            .0
            .iter()
            .any(|pixel| *pixel != [255, 255, 255, 255])
    );
    let snapshot = session.runtime.snapshot().map_err(to_string)?;
    assert!(snapshot.contains("Visible title"));
    assert!(!snapshot.contains("Hidden"));
    Ok(())
}

#[test]
fn document_lifecycle_mutation_is_present_in_the_initial_browser_frame() -> TestResult {
    let session = start(
        r#"<p id=status style="background: #ef4444; padding: 12px">Waiting</p>
<script>
document.addEventListener('DOMContentLoaded', () => {
  const status = document.getElementById('status');
  status.textContent = `Ready:${document.readyState}`;
  status.style.backgroundColor = '#35a853';
});
</script>"#,
    )?;
    let frame = session
        .latest_frame()
        .ok_or_else(|| "initial lifecycle frame must exist".to_string())?;
    let snapshot = session.runtime.snapshot().map_err(to_string)?;

    assert!(snapshot.contains("Ready:interactive"), "{snapshot}");
    assert!(snapshot.contains("background-color: #35a853"), "{snapshot}");
    assert!(frame_contains_rgb(frame, [53, 168, 83]));
    assert!(!frame_contains_rgb(frame, [239, 68, 68]));
    Ok(())
}

#[test]
fn body_layout_rules_do_not_expand_descendant_boxes() -> TestResult {
    let session = start(
        r#"<style>body { min-height: 720px; background: #ef4444; color: #172554; }</style><p>Visible body text</p>"#,
    )?;
    let frame = session
        .latest_frame()
        .ok_or_else(|| "body layout frame must exist".to_string())?;

    assert!(frame_contains_rgb(frame, [239, 68, 68]));
    assert!(
        session.scroll_geometry.content_height < 800.0,
        "{}",
        session.scroll_geometry.content_height
    );
    Ok(())
}

fn metadata_document() -> &'static str {
    r#"<!doctype html><html><head><title>Hidden</title><style>h1 { color: #0b74c7; }</style><script>window.hidden = true;</script></head><body><h1>Visible title</h1><p>Visible body</p></body></html>"#
}
