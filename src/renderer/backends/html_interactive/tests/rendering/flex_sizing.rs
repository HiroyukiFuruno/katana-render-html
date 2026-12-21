use super::svg_helpers::{colored_card_dimensions, rect_width_for_fill};
use super::*;

#[test]
fn flex_flow_positions_items_with_css_gap() -> TestResult {
    let mut session = start(two_card_document!(
        "display: flex; gap: 10px; width: 280px;",
        "width: 100px; height: 40px;"
    ))?;
    let layout = session.layout().map_err(to_string)?;

    assert!(
        layout
            .svg
            .contains(r##"<rect x="8" y="8" width="100" height="40" fill="#ef4444"/>"##),
        "{}",
        layout.svg
    );
    assert!(
        layout
            .svg
            .contains(r##"<rect x="118" y="8" width="100" height="40" fill="#3b82f6"/>"##),
        "{}",
        layout.svg
    );
    Ok(())
}

#[test]
fn flex_flow_resolves_percentage_item_width_once() -> TestResult {
    let mut session = start(
        r#"<main style="display:flex; width:280px">
<section style="width:50%; height:40px; background:#ef4444">Half width</section>
</main>"#,
    )?;
    let layout = session.layout().map_err(to_string)?;

    assert!(
        layout
            .svg
            .contains(r##"<rect x="8" y="8" width="140" height="40" fill="#ef4444"/>"##),
        "{}",
        layout.svg
    );
    Ok(())
}

#[test]
fn flex_one_uses_zero_basis_and_distributes_equal_card_widths() -> TestResult {
    let mut session = start(
        r#"<main style="display:flex;width:280px;gap:8px;align-items:stretch;font-family:'Times New Roman'">
<section style="box-sizing:border-box;flex:1;padding:8px;background:#ef4444">Short</section>
<span style="flex-shrink:0">→</span>
<section style="box-sizing:border-box;flex:1;padding:8px;background:#35a853">A much longer card label</section>
<span style="flex-shrink:0">→</span>
<section style="box-sizing:border-box;flex:1;padding:8px;background:#2457d6">Medium label</section>
</main>"#,
    )?;
    let layout = session.layout().map_err(to_string)?;
    let (widths, heights) = colored_card_dimensions(&layout.svg)?;

    assert!(
        (widths[0] - widths[1]).abs() <= 1.0,
        "{:?}\n{}",
        widths,
        layout.svg
    );
    assert!(
        (widths[1] - widths[2]).abs() <= 1.0,
        "{:?}\n{}",
        widths,
        layout.svg
    );
    assert_eq!(heights, [heights[0]; 3], "{}", layout.svg);
    assert!(heights[0] > 60.0, "{:?}\n{}", heights, layout.svg);
    Ok(())
}

#[test]
fn flex_grow_distributes_content_space_after_each_items_box_edges() -> TestResult {
    let mut session = start_with_viewport(
        r#"<main style="display:flex;width:1078px;gap:22px">
<section style="flex:1;padding:20px 24px;border:1px solid #111;background:#ef4444">One</section>
<section style="flex:2;padding:20px 24px;border:1px solid #111;background:#35a853">Two</section>
</main>"#,
        1_200,
        240,
    )?;
    let layout = session.layout().map_err(to_string)?;
    let first = rect_width_for_fill(&layout.svg, "#ef4444")?;
    let second = rect_width_for_fill(&layout.svg, "#35a853")?;

    assert!(
        (first - 368.666_66).abs() <= 0.5,
        "{}\n{}",
        first,
        layout.svg
    );
    assert!(
        (second - 687.333_3).abs() <= 0.5,
        "{}\n{}",
        second,
        layout.svg
    );
    Ok(())
}

#[test]
fn flex_flow_paints_a_direct_text_node() -> TestResult {
    let mut session = start(r#"<main style="display:flex; width:280px">Direct flow text</main>"#)?;
    let layout = session.layout().map_err(to_string)?;

    assert!(layout.svg.contains("Direct flow text"), "{}", layout.svg);
    Ok(())
}
