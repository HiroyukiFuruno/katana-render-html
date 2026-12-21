use super::*;

macro_rules! hidden_card_document {
    ($main_style:literal, $item_size:literal) => {
        concat!(
            "<main style=\"",
            $main_style,
            "\">\n<section hidden style=\"",
            $item_size,
            " background:#ef4444\">Hidden</section>\n<section style=\"",
            $item_size,
            " background:#3b82f6\">Visible</section>\n</main>"
        )
    };
}

#[test]
fn hidden_flex_item_does_not_consume_width_or_gap() -> TestResult {
    let mut session = start(hidden_card_document!(
        "display:flex; gap:10px; width:280px",
        "width:100px; height:40px;"
    ))?;
    let layout = session.layout().map_err(to_string)?;

    assert_hidden_card_paint(
        &layout.svg,
        r##"<rect x="8" y="8" width="100" height="40" fill="#3b82f6"/>"##,
    );
    Ok(())
}

#[test]
fn hidden_grid_item_does_not_consume_a_track_or_gap() -> TestResult {
    let mut session = start(hidden_card_document!(
        "display:grid; grid-template-columns:100px 100px; gap:10px; width:280px",
        "height:40px;"
    ))?;
    let layout = session.layout().map_err(to_string)?;

    assert_hidden_card_paint(
        &layout.svg,
        r##"<rect x="8" y="8" width="100" height="40" fill="#3b82f6"/>"##,
    );
    Ok(())
}

#[test]
fn hidden_grid_item_preserves_first_track_position_for_following_items() -> TestResult {
    let mut session = start(hidden_card_document!(
        "display:grid; grid-template-columns:70px 150px; gap:10px; width:280px",
        "height:40px;"
    ))?;
    let layout = session.layout().map_err(to_string)?;

    assert_hidden_card_paint(
        &layout.svg,
        r##"<rect x="8" y="8" width="70" height="40" fill="#3b82f6"/>"##,
    );
    Ok(())
}

fn assert_hidden_card_paint(svg: &str, expected_rect: &str) {
    assert!(svg.contains(expected_rect), "{svg}");
    assert!(!svg.contains("Hidden"), "{svg}");
}
