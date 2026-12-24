use super::*;

#[test]
fn responsive_anonymized_sidebar_keeps_its_declared_width() -> TestResult {
    let html = include_str!(concat!(
        env!("CARGO_MANIFEST_DIR"),
        "/tests/fixtures/html/anonymized-requirements.html"
    ));
    assert!(
        start_with_viewport(html, 620, 900).is_ok_and(|mut session| {
            element_box_for_id(&mut session, "sidebar").is_ok_and(|sidebar| {
                session
                    .runtime
                    .query_feature_node("main")
                    .is_some_and(|main_node_id| {
                        session
                            .element_boxes
                            .iter()
                            .find(|element| element.node_id == main_node_id.0)
                            .is_some_and(|main| {
                                (sidebar.width - 620.0).abs() < 1.0 && main.y > sidebar.y
                            })
                    })
            })
        }),
        "responsive flex column must retain the sidebar width and stack main content"
    );
    Ok(())
}

#[test]
fn multicolumn_paragraph_boxes_follow_chrome_column_geometry() -> TestResult {
    let html = include_str!(concat!(
        env!("CARGO_MANIFEST_DIR"),
        "/tests/fixtures/html/library-reservation-fidelity.html"
    ));
    let mut session = start_with_viewport(html, 1280, 900)?;
    let first = element_box_for_id(&mut session, "column-p1")?;
    let second = element_box_for_id(&mut session, "column-p2")?;
    let fourth = element_box_for_id(&mut session, "column-p4")?;
    assert_wide_column_geometry(&first, &second, &fourth);

    let mut narrow = start_with_viewport(html, 620, 900)?;
    let narrow_first = element_box_for_id(&mut narrow, "column-p1")?;
    let narrow_fourth = element_box_for_id(&mut narrow, "column-p4")?;
    assert!((narrow_fourth.x - narrow_first.x).abs() < 1.0);
    Ok(())
}

#[test]
fn explicit_table_height_is_distributed_across_unconstrained_rows() -> TestResult {
    let html = r#"<style>
html, body { margin: 0; }
table { border-collapse: collapse; width: 200px; height: 100px; }
td { padding: 0; line-height: 20px; }
</style>
<table><tr><td id=first>First</td></tr><tr><td id=second>Second</td></tr><tr><td id=third>Third</td></tr></table>"#;
    let mut session = start_with_viewport(html, 320, 240)?;
    let first = element_box_for_id(&mut session, "first")?;
    let second = element_box_for_id(&mut session, "second")?;
    let third = element_box_for_id(&mut session, "third")?;
    assert!((first.width - 200.0).abs() < 0.001);
    assert!(second.y > first.y);
    assert!(third.y > second.y);
    assert!(((first.height + second.height + third.height) - 100.0).abs() < 0.001);
    Ok(())
}

fn assert_wide_column_geometry(
    first: &super::super::super::types::ElementBox,
    second: &super::super::super::types::ElementBox,
    fourth: &super::super::super::types::ElementBox,
) {
    assert!(first.width > 400.0 && first.height > 70.0);
    assert!(second.y > first.y);
    assert!((fourth.x - first.x) > 400.0);
    assert!((fourth.y - first.y).abs() < 1.0);
    assert!((fourth.height - first.height).abs() < 1.0);
}
