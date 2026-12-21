use super::svg_helpers::{text_baseline_for, text_x_for};
use super::*;

pub(super) fn assert_grid_list_geometry(
    session: &mut super::super::super::HtmlInteractiveSession,
    svg: &str,
) -> TestResult {
    let first = element_box_for_id(session, "grid-first")?;
    let second = element_box_for_id(session, "grid-second")?;
    let root = element_box_for_id(session, "grid-list")?;
    let link = element_box_for_id(session, "grid-link-first")?;
    assert!(first.width > 100.0 && first.height >= 56.0, "{svg}");
    assert!(
        second.x > first.x && (second.y - first.y).abs() < 0.1,
        "{svg}"
    );
    assert!(link.x >= first.x + 8.0 && link.y >= first.y + 8.0, "{svg}");
    assert!(text_x_for(svg, "1.")? < first.x, "{svg}");
    assert_eq!(
        text_baseline_for(svg, "1.")?,
        text_baseline_for(svg, "Grid one")?,
        "{svg}"
    );
    assert!(root.y + root.height >= second.y + second.height, "{svg}");
    Ok(())
}

pub(super) fn assert_flex_list_geometry(
    session: &mut super::super::super::HtmlInteractiveSession,
    svg: &str,
) -> TestResult {
    let first = element_box_for_id(session, "flex-first")?;
    let second = element_box_for_id(session, "flex-second")?;
    let root = element_box_for_id(session, "flex-list")?;
    let link = element_box_for_id(session, "flex-link-first")?;
    assert!(
        first.x < second.x && (second.y - first.y).abs() < 0.1,
        "{svg}"
    );
    assert!(first.height >= 56.0 && second.height >= 56.0, "{svg}");
    assert!(link.x >= first.x + 8.0 && link.y >= first.y + 8.0, "{svg}");
    assert!(text_x_for(svg, "•")? < first.x, "{svg}");
    assert_eq!(
        text_baseline_for(svg, "•")?,
        text_baseline_for(svg, "Flex one")?,
        "{svg}"
    );
    assert!(root.y + root.height >= second.y + second.height, "{svg}");
    Ok(())
}
