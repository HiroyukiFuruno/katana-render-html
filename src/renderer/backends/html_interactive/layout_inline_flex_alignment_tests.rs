use super::{CssStyle, flex_cross_alignment};

#[test]
fn parsed_cross_alignment_preserves_unsafe_and_safe_offsets() {
    let alignments = [
        (None, 0.0),
        (Some("center"), 10.0),
        (Some("unsafe center"), 10.0),
        (Some("safe center"), 0.0),
        (Some("end"), 20.0),
        (Some("unsafe end"), 20.0),
        (Some("safe end"), 0.0),
        (Some("flex-end"), 20.0),
        (Some("unsafe flex-end"), 20.0),
        (Some("safe flex-end"), 0.0),
    ];
    for direction in ["row", "row-reverse", "column", "column-reverse"] {
        for (alignment, expected_offset) in alignments {
            assert_cross_alignment_case(direction, alignment, expected_offset);
        }
    }
}

fn assert_cross_alignment_case(direction: &str, alignment: Option<&str>, expected_offset: f32) {
    let mut style = CssStyle::browser_default();
    style.apply("flex-direction", direction);
    assert_eq!(style.align_items, None);
    if let Some(alignment) = alignment {
        style.apply("align-items", alignment);
        assert!(style.align_items.is_some(), "{alignment}");
    }
    assert_eq!(
        flex_cross_alignment(&style, 40.0, 20.0),
        expected_offset,
        "{direction} {alignment:?}"
    );
    assert_eq!(flex_cross_alignment(&style, 10.0, 20.0), 0.0);
}
