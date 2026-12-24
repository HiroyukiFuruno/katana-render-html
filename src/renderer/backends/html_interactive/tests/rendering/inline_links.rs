use super::svg_helpers::text_baseline_for;
use super::*;

#[test]
fn consecutive_inline_block_links_share_a_row_and_keep_exact_hit_boxes() -> TestResult {
    let mut session = start(
        r##"<style>
main { width: 280px; }
a { display: inline-block; margin-right: 8px; padding: 6px; background: #b99aff; }
</style>
<main><a href="#one">First link</a> <a href="#two">Second link</a></main>"##,
    )?;
    let layout = session.layout().map_err(to_string)?;

    assert_eq!(layout.hit_targets.len(), 2);
    let first = &layout.hit_targets[0];
    let second = &layout.hit_targets[1];
    assert!(second.x >= first.x + first.width + 8.0);
    assert_eq!(second.y, first.y);
    assert!(first.width < 120.0);
    assert!(second.width < 120.0);
    Ok(())
}

#[test]
fn default_link_keeps_a_click_target_after_inline_flow_layout() -> TestResult {
    let mut session = start("<a href=guide/next.html>Next</a>")?;
    let layout = session.layout().map_err(to_string)?;

    assert_eq!(layout.hit_targets.len(), 1, "{}", layout.svg);
    assert_eq!(
        layout.hit_targets[0].node_id,
        session.hit_targets[0].node_id
    );
    Ok(())
}

#[test]
fn nested_phrasing_content_shares_one_inline_line_inside_a_flex_item() -> TestResult {
    let mut session = start(
        r#"<main style="display:flex;align-items:center;width:280px">
<span><b>2</b> / <span>14</span></span>
</main>"#,
    )?;
    let layout = session.layout().map_err(to_string)?;

    let first_y = text_baseline_for(&layout.svg, "2")?;
    let separator_y = text_baseline_for(&layout.svg, "/")?;
    let total_y = text_baseline_for(&layout.svg, "14")?;

    assert_eq!(separator_y, first_y, "{}", layout.svg);
    assert_eq!(total_y, first_y, "{}", layout.svg);
    Ok(())
}
