use super::*;

pub(super) fn assert_target_exists(
    session: &mut super::super::super::HtmlInteractiveSession,
    id: &str,
) -> TestResult {
    let node_id = session
        .runtime
        .node_for_element_id(id)
        .ok_or_else(|| format!("{id} node must exist"))?
        .0;
    assert!(
        session
            .hit_targets
            .iter()
            .any(|target| target.node_id == node_id)
    );
    Ok(())
}

pub(super) fn element_box_for_id(
    session: &mut super::super::super::HtmlInteractiveSession,
    id: &str,
) -> TestResult<super::super::super::types::ElementBox> {
    let node_id = session
        .runtime
        .node_for_element_id(id)
        .ok_or_else(|| format!("{id} node is missing"))?
        .0;
    session
        .element_boxes
        .iter()
        .find(|element| element.node_id == node_id)
        .cloned()
        .ok_or_else(|| format!("{id} layout box is missing"))
}
