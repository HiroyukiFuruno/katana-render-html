use super::*;

#[test]
fn horizontal_auto_margins_center_a_max_width_block_in_the_viewport() -> TestResult {
    let mut session = start(
        r#"<style>html, body { margin: 0; } #centered { max-width: 100px; margin: 0 auto; height: 20px; background: #ef4444; }</style><main id=centered></main>"#,
    )?;
    let node_id = session
        .runtime
        .node_for_element_id("centered")
        .ok_or_else(|| "centered node is missing".to_string())?
        .0;
    let element = session
        .element_boxes
        .iter()
        .find(|element| element.node_id == node_id)
        .ok_or_else(|| "centered layout box is missing".to_string())?;

    assert!((element.x - 110.0).abs() < 0.01, "{element:?}");
    assert!((element.width - 100.0).abs() < 0.01, "{element:?}");
    Ok(())
}

#[test]
fn markerless_inline_list_items_share_one_inline_row() -> TestResult {
    let mut session = start(
        r#"<style>html, body { margin: 0; } ul { margin: 0; padding: 0; list-style: none; } li { display: inline; }</style><ul><li id=all>All</li><li id=active>Active</li><li id=completed>Completed</li></ul>"#,
    )?;
    let boxes = ["all", "active", "completed"]
        .map(|id| element_box_for_id(&mut session, id))
        .into_iter()
        .collect::<Result<Vec<_>, _>>()?;

    assert!(boxes.windows(2).all(|pair| pair[0].x < pair[1].x));
    assert!(
        boxes
            .windows(2)
            .all(|pair| (pair[0].y - pair[1].y).abs() < 0.01)
    );
    Ok(())
}

#[test]
fn inline_anchor_filters_keep_intrinsic_width_and_single_line_height() -> TestResult {
    let mut session = start(
        r##"<style>
html, body { margin: 0; font: 14px/1.4 Arial, sans-serif; }
#host { position: relative; width: 550px; height: 40px; }
#filters { position: absolute; left: 0; right: 0; margin: 0; padding: 0; list-style: none; text-align: center; }
#filters li { display: inline; }
#filters a { margin: 3px; padding: 3px 7px; border: 1px solid transparent; text-decoration: none; }
</style>
<footer id=host><ul id=filters>
<li><a id=all href="#/">All</a></li>
<li><a id=active href="#/active">Active</a></li>
<li><a id=completed href="#/completed">Completed</a></li>
</ul></footer>"##,
    )?;
    let boxes = ["all", "active", "completed"]
        .map(|id| element_box_for_id(&mut session, id))
        .into_iter()
        .collect::<Result<Vec<_>, _>>()?;

    assert_filter_boxes(&boxes);
    Ok(())
}

fn assert_filter_boxes(boxes: &[super::super::super::types::ElementBox]) {
    assert!(
        boxes.iter().all(|element| element.height < 30.0),
        "{boxes:?}"
    );
    assert!(
        boxes
            .windows(2)
            .all(|pair| (pair[0].y - pair[1].y).abs() < 0.01),
        "{boxes:?}"
    );
    assert!(
        boxes.windows(2).all(|pair| pair[0].x < pair[1].x),
        "{boxes:?}"
    );
}

#[test]
fn floats_leave_absolute_static_position_on_the_parent_content_line() -> TestResult {
    let mut session = start(
        r#"<style>
html, body { margin: 0; font: 14px/1.4 Arial, sans-serif; }
#host { position: relative; box-sizing: border-box; width: 300px; height: 41px; padding: 10px 15px; border-top: 1px solid #ddd; }
#count { float: left; }
#right { float: right; }
#filters { position: absolute; left: 0; right: 0; margin: 0; padding: 0; }
</style>
<footer id=host><span id=count>1 item left</span><ul id=filters></ul><span id=right>Clear</span></footer>"#,
    )?;
    let boxes = ["host", "count", "filters", "right"]
        .map(|id| element_box_for_id(&mut session, id))
        .into_iter()
        .collect::<Result<Vec<_>, _>>()?;

    assert!((boxes[0].height - 41.0).abs() < 0.01, "{boxes:?}");
    assert!((boxes[1].y - boxes[2].y).abs() < 0.01, "{boxes:?}");
    assert!((boxes[3].y - boxes[2].y).abs() < 0.01, "{boxes:?}");
    assert!(boxes[3].x > boxes[1].x, "{boxes:?}");
    Ok(())
}

#[test]
fn structural_html_is_laid_out_as_tables_lists_rules_and_wrapped_text() -> TestResult {
    let session = start(
        r#"<main style="padding: 6px; margin: 4px; width: 280px; min-height: 120px; border: 1px solid #334155">
plain text that must use the direct text rendering path rather than a label
<hr style="border: 1px solid #dc2626">
<ul><li>unordered first</li><li>unordered second</li></ul>
<ol><li>ordered first</li><li>ordered second</li></ol>
<table><thead><tr><th>Feature</th><th>Status</th></tr></thead><tbody><tr></tr><tr><td>Direct runtime frame</td><td>Ready</td></tr></tbody></table>
<p style="display: none">hidden body content</p>
</main>"#,
    )?;
    let frame = session
        .latest_frame()
        .ok_or_else(|| "structural frame must exist".to_string())?;

    assert!(
        frame
            .pixels
            .as_chunks::<4>()
            .0
            .iter()
            .any(|pixel| *pixel != [255, 255, 255, 255])
    );
    let snapshot = session.runtime.snapshot().map_err(to_string)?;
    assert!(snapshot.contains("Direct runtime frame"));
    Ok(())
}
