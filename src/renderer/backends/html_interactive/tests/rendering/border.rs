use super::*;

#[test]
fn per_edge_borders_override_uniform_border_and_contribute_to_box_geometry() -> TestResult {
    let mut session = start(
        r#"<main style="width:100px;height:40px;border:1px solid #999999;border-left:6px solid #111111;border-left-color:#2457d6;border-top:3px solid #e11d48;background:#ffffff">Edge content</main>"#,
    )?;
    let layout = session.layout().map_err(to_string)?;

    assert!(
        layout
            .svg
            .contains(r##"stroke="#2457d6" stroke-width="6""##),
        "{}",
        layout.svg
    );
    assert!(
        layout
            .svg
            .contains(r##"stroke="#e11d48" stroke-width="3""##),
        "{}",
        layout.svg
    );
    assert!(
        layout.svg.contains(r#"<text x="14""#),
        "left border must offset content: {}",
        layout.svg
    );
    Ok(())
}

#[test]
fn percentage_border_radius_resolves_against_both_box_axes() -> TestResult {
    let mut session = start(
        r#"<div style="width:40px;height:40px;border-radius:50%;background:#2457d6"></div>"#,
    )?;
    let layout = session.layout().map_err(to_string)?;

    assert!(
        layout.svg.contains(
            r##"<rect x="8" y="8" width="40" height="40" rx="20" ry="20" fill="#2457d6"/>"##
        ),
        "{}",
        layout.svg
    );
    Ok(())
}

#[test]
fn border_color_uses_the_color_component_not_the_border_style() {
    assert_eq!(
        super::super::super::document::border_color("1px solid #93b4cf"),
        Some("#93b4cf".to_string())
    );
    assert_eq!(
        super::super::super::document::border_color("2px dashed red"),
        Some("red".to_string())
    );
    assert_eq!(
        super::super::super::document::border_color("1px solid rgba(175, 47, 47, 0.2)"),
        Some("rgba(175, 47, 47, 0.2)".to_string())
    );
    assert_eq!(super::super::super::document::border_color("solid"), None);
    assert_eq!(
        super::super::super::document::border_color("url(missing.png) center"),
        None
    );
}
