use super::shared_support::assert_target_exists;
use super::*;

#[test]
fn styled_details_paints_its_closed_summary_container() -> TestResult {
    let session = start(
        r#"<style>details { background: #c4e2ff; border: 1px solid #2563eb; padding: 8px; }</style><details><summary>More</summary><p>Hidden panel</p></details>"#,
    )?;
    let frame = session
        .latest_frame()
        .ok_or_else(|| "initial frame must exist".to_string())?;
    assert!(frame_contains_rgb(frame, [196, 226, 255]));
    Ok(())
}

#[test]
fn standalone_summary_paints_without_becoming_a_details_toggle_target() -> TestResult {
    let session = start("<summary>Standalone summary</summary>")?;
    let frame = session
        .latest_frame()
        .ok_or_else(|| "summary frame must exist".to_string())?;

    assert!(
        frame
            .pixels
            .as_chunks::<4>()
            .0
            .iter()
            .any(|pixel| *pixel != [255, 255, 255, 255])
    );
    assert!(session.hit_targets.is_empty());
    Ok(())
}

#[test]
fn styled_summary_and_link_paint_their_clickable_boxes() -> TestResult {
    let mut session = start(styled_link_document())?;
    let frame = session
        .latest_frame()
        .ok_or_else(|| "initial frame must exist".to_string())?;
    assert!(frame_contains_rgb(frame, [219, 234, 254]));
    assert!(frame_contains_rgb(frame, [237, 233, 254]));
    assert_target_exists(&mut session, "more")?;
    assert_target_exists(&mut session, "next")
}

fn styled_link_document() -> &'static str {
    r#"<style>
summary { background: #dbeafe; border: 1px solid #2563eb; padding: 8px; }
a { background: #ede9fe; border: 1px solid #7c3aed; padding: 8px; }
</style><details><summary id=more>More</summary><p>Hidden panel</p></details><a id=next href=next.html style="color:#4c1d95">Next</a>"#
}
