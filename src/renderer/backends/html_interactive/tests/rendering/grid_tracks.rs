use super::svg_helpers::rect_height_for_fill;
use super::*;

#[test]
fn grid_flow_positions_items_in_declared_columns() -> TestResult {
    let mut session = start(two_card_document!(
        "display: grid; grid-template-columns: repeat(2, 1fr); gap: 12px; width: 280px;",
        "height: 40px;"
    ))?;
    let layout = session.layout().map_err(to_string)?;

    assert!(
        layout
            .svg
            .contains(r##"<rect x="8" y="8" width="134" height="40" fill="#ef4444"/>"##),
        "{}",
        layout.svg
    );
    assert!(
        layout
            .svg
            .contains(r##"<rect x="154" y="8" width="134" height="40" fill="#3b82f6"/>"##),
        "{}",
        layout.svg
    );
    Ok(())
}

#[test]
fn grid_default_alignment_stretches_each_item_to_its_own_row_height() -> TestResult {
    let mut session = start(
        r#"<main style="display:grid;grid-template-columns:100px 100px;gap:10px;width:210px">
<section style="padding:4px;background:#ef4444">A</section>
<section style="padding:24px 4px;background:#35a853">B</section>
<section style="padding:4px;background:#2457d6">C</section>
<section style="padding:12px 4px;background:#b99aff">D</section>
</main>"#,
    )?;
    let layout = session.layout().map_err(to_string)?;
    let first = rect_height_for_fill(&layout.svg, "#ef4444")?;
    let second = rect_height_for_fill(&layout.svg, "#35a853")?;
    let third = rect_height_for_fill(&layout.svg, "#2457d6")?;
    let fourth = rect_height_for_fill(&layout.svg, "#b99aff")?;

    assert!((first - second).abs() < 0.1, "{}", layout.svg);
    assert!((third - fourth).abs() < 0.1, "{}", layout.svg);
    assert!(first > third, "{}", layout.svg);
    Ok(())
}

#[test]
fn grid_flow_preserves_fixed_and_fractional_track_sizes() -> TestResult {
    let mut session = start(two_card_document!(
        "display: grid; grid-template-columns: 100px 1fr; gap: 12px; width: 280px;",
        "height: 40px;"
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
            .contains(r##"<rect x="120" y="8" width="168" height="40" fill="#3b82f6"/>"##),
        "{}",
        layout.svg
    );
    Ok(())
}

#[test]
fn grid_flow_positions_minmax_fraction_tracks_in_columns() -> TestResult {
    let mut session = start(two_card_document!(
        "display: grid; grid-template-columns: minmax(80px, 1fr) minmax(120px, 1fr); gap: 10px; width: 310px;",
        "height: 40px;"
    ))?;
    let layout = session.layout().map_err(to_string)?;

    // 指定幅310pxからgap10pxを引いた300pxを、2本の1frに等分する。
    assert!(
        layout
            .svg
            .contains(r##"<rect x="8" y="8" width="150" height="40" fill="#ef4444"/>"##),
        "{}",
        layout.svg
    );
    assert!(
        layout
            .svg
            .contains(r##"<rect x="168" y="8" width="150" height="40" fill="#3b82f6"/>"##),
        "{}",
        layout.svg
    );
    Ok(())
}

#[test]
fn grid_flow_resolves_percentage_item_width_once() -> TestResult {
    let mut session = start(
        r#"<main style="display:grid; grid-template-columns:1fr; width:280px">
<section style="width:50%; height:40px; background:#3b82f6">Half width</section>
</main>"#,
    )?;
    let layout = session.layout().map_err(to_string)?;

    assert!(
        layout
            .svg
            .contains(r##"<rect x="8" y="8" width="140" height="40" fill="#3b82f6"/>"##),
        "{}",
        layout.svg
    );
    Ok(())
}
