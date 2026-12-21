use super::*;

#[test]
fn opacity_wraps_the_complete_element_paint() -> TestResult {
    let mut session =
        start(r#"<div style="width:40px;height:40px;background:#2457d6;opacity:0.3">Dim</div>"#)?;
    let layout = session.layout().map_err(to_string)?;

    assert!(
        layout.svg.contains(r#"<g opacity="0.3"><rect"#),
        "{}",
        layout.svg
    );
    assert!(layout.svg.contains("</text></g>"), "{}", layout.svg);
    Ok(())
}

#[test]
fn disabled_pseudo_class_applies_stateful_control_style() -> TestResult {
    let mut session = start(
        r#"<style>button:disabled { opacity: 0.3; }</style><button disabled>Previous</button>"#,
    )?;
    let layout = session.layout().map_err(to_string)?;

    assert!(
        layout.svg.contains(r#"<g opacity="0.3">"#),
        "{}",
        layout.svg
    );
    Ok(())
}

#[test]
fn text_transform_and_font_features_reach_the_painted_svg() -> TestResult {
    let mut session = start(
        r#"<p style='font-family:"Hiragino Sans";text-transform:uppercase;font-feature-settings:"palt" 1'>（LibreChat）</p>"#,
    )?;
    let layout = session.layout().map_err(to_string)?;

    assert!(
        layout.svg.contains(">（LIBRECHAT）</text>"),
        "{}",
        layout.svg
    );
    assert!(
        layout.svg.contains(" dx=\"") || layout.svg.contains(" textLength=\""),
        "{}",
        layout.svg
    );
    assert!(!layout.svg.contains(">ibreChat</"), "{}", layout.svg);
    assert!(
        layout
            .svg
            .contains("font-feature-settings=\"&quot;palt&quot; 1\""),
        "{}",
        layout.svg
    );
    Ok(())
}
