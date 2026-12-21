use super::*;

const STRUCTURED_CASCADE_DOCUMENT: &str = r#"<style>
:root { --accent: #123456; }
body { margin: 0; }
.shell { display: flex; gap: 8px; }
.card { width: 80px; height: 40px; background: var(--accent); }
.card[data-tone="priority"] { width: 120px; background: #ef4444 !important; }
#priority { background: #3b82f6; }
@media screen and (min-width: 300px) {
  .shell { display: grid; grid-template-columns: 80px 120px; }
}
</style>
<main class=shell>
  <section class=card>Variable</section>
  <section id=priority class=card data-tone=priority>Important</section>
</main>"#;

#[test]
fn inline_style_applies_box_font_and_visibility_declarations() -> TestResult {
    let session = start(
        r#"<p style="color: #14532d; background: #bbf7d0; border: 2px dashed #166534; padding: 8px; margin-top: 4px; margin-bottom: 6px; width: 240px; height: 48px; min-height: 64px; font-size: 18px; line-height: 24px; font-weight: 700; text-decoration: underline; letter-spacing: 1px; malformed">Styled content</p>"#,
    )?;
    let frame = session
        .latest_frame()
        .ok_or_else(|| "styled frame must exist".to_string())?;

    assert!(frame_contains_rgb(frame, [187, 247, 208]));
    assert!(frame_contains_rgb(frame, [20, 83, 45]));
    Ok(())
}

#[test]
fn compound_child_and_descendant_selectors_control_paint() -> TestResult {
    let session = start(
        r#"<style>
main > section.card[data-state="ready"] p.message.emphasis {
  background: #35a853;
  color: #17372a;
  padding: 4px;
}
</style>
<main>
  <section class="card" data-state="ready">
    <p class="message emphasis">Selector target</p>
  </section>
  <section class="card" data-state="pending">
    <p class="message emphasis">Non-target</p>
  </section>
</main>"#,
    )?;
    let frame = session
        .latest_frame()
        .ok_or_else(|| "selector frame must exist".to_string())?;

    assert!(frame_contains_rgb(frame, [53, 168, 83]));
    Ok(())
}

#[test]
fn structured_cascade_applies_variables_important_grid_and_media_query() -> TestResult {
    let mut session = start(STRUCTURED_CASCADE_DOCUMENT)?;
    let layout = session.layout().map_err(to_string)?;
    assert_structured_cascade_svg(&layout.svg);
    Ok(())
}

#[test]
fn author_body_margin_and_background_own_the_complete_viewport() -> TestResult {
    let mut session = start(
        r#"<style>html, body { margin: 0; background: #123456; }</style><p>Full viewport</p>"#,
    )?;
    let layout = session.layout().map_err(to_string)?;

    assert!(
        layout
            .svg
            .contains(r##"<rect x="0" y="0" width="320" height="240" fill="#123456"/>"##),
        "{}",
        layout.svg
    );
    Ok(())
}

#[test]
fn url_attribute_selector_controls_stylesheet_paint() -> TestResult {
    let session = start(
        r#"<style>
a[href="https://example.com"] { background: #35a853; padding: 4px; }
</style>
<a href="https://example.com">Matching URL</a>
<a href="https://example.net">Different URL</a>"#,
    )?;
    let frame = session
        .latest_frame()
        .ok_or_else(|| "selector frame must exist".to_string())?;

    assert!(frame_contains_rgb(frame, [53, 168, 83]));
    Ok(())
}

#[test]
fn four_value_box_shorthands_control_painted_geometry() -> TestResult {
    let mut session = start(
        r#"<main style="background: #123456; line-height:22px; margin: 2px 4px 6px 8px; padding: 10px 12px 14px 16px"><p>Box model</p></main>"#,
    )?;
    let layout = session.layout().map_err(to_string)?;

    assert!(
        layout
            .svg
            .contains(r##"<rect x="16" y="8" width="292" height="78" fill="#123456"/>"##),
        "{}",
        layout.svg
    );
    Ok(())
}

#[test]
fn more_specific_padding_longhand_wins_over_later_shorthand_during_paint() -> TestResult {
    let mut session = start(
        r#"<style>
.card { padding-left: 20px; }
div { padding: 0; }
</style>
<div class="card">Cascade text</div>"#,
    )?;
    let layout = session.layout().map_err(to_string)?;

    assert!(layout.svg.contains(r#"<text x="28""#), "{}", layout.svg);
    Ok(())
}

fn assert_structured_cascade_svg(svg: &str) {
    assert!(
        svg.contains(r##"<rect x="0" y="0" width="80" height="40" fill="#123456"/>"##),
        "{svg}"
    );
    assert!(
        svg.contains(r##"<rect x="88" y="0" width="120" height="40" fill="#ef4444"/>"##),
        "{svg}"
    );
}
