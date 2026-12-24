use super::svg_helpers::{text_baseline_for, text_x_for};
use super::*;

#[test]
fn anonymous_text_is_centered_inside_a_fixed_size_flex_badge() -> TestResult {
    let mut session = start(
        r#"<style>
html, body { margin: 0; }
.badge {
  width: 46px; height: 46px; border-radius: 50%;
  background: #1e3a8a; color: #fff;
  display: flex; align-items: center; justify-content: center;
  font-family: Arial, sans-serif; font-weight: 700; font-size: 20px;
}
</style><div class="badge">1</div>"#,
    )?;
    let layout = session.layout().map_err(to_string)?;
    let text_x = text_x_for(&layout.svg, "1")?;
    let text_y = text_baseline_for(&layout.svg, "1")?;

    assert!((text_x - 17.4375).abs() <= 1.5, "{}", layout.svg);
    assert_eq!(text_y, 30.0, "{}", layout.svg);
    Ok(())
}

#[test]
fn anonymous_text_is_centered_inside_a_border_box_flex_pager_button() -> TestResult {
    let mut session = start(
        r#"<style>
* { box-sizing: border-box; }
html, body { margin: 0; }
button {
  width: 40px; height: 40px; border-radius: 50%;
  border: 1px solid #bfbfbf; background: #fff; color: #1a1a1a;
  font-family: Arial, sans-serif; font-size: 18px;
  display: flex; align-items: center; justify-content: center;
}
</style><button>‹</button>"#,
    )?;
    let layout = session.layout().map_err(to_string)?;
    let text_x = text_x_for(&layout.svg, "‹")?;
    let text_y = text_baseline_for(&layout.svg, "‹")?;
    assert_eq!(layout.hit_targets.len(), 1, "{}", layout.svg);
    let target = &layout.hit_targets[0];

    assert_eq!(
        [target.width, target.height],
        [40.0, 40.0],
        "{}",
        layout.svg
    );
    assert!((text_x - 17.0).abs() <= 1.0, "{}", layout.svg);
    assert!((text_y - 25.0).abs() <= 2.0, "{}", layout.svg);
    Ok(())
}

#[test]
fn parsed_flex_button_safety_preserves_text_coordinates() -> TestResult {
    let alignment_groups: [(&[&str], bool); 2] = [
        (&["center", "unsafe center"], true),
        (
            &[
                "safe center",
                "end",
                "unsafe end",
                "safe end",
                "flex-end",
                "unsafe flex-end",
                "safe flex-end",
            ],
            false,
        ),
    ];
    for direction in ["row", "row-reverse", "column", "column-reverse"] {
        assert_parsed_button_safety_case(direction, alignment_groups)?;
    }
    Ok(())
}

fn assert_parsed_button_safety_case(
    direction: &str,
    alignment_groups: [(&[&str], bool); 2],
) -> TestResult {
    let default_coordinates = parsed_button_text_coordinates(direction, None)?;
    let centered_coordinates = parsed_button_text_coordinates(direction, Some("center"))?;
    assert_eq!(default_coordinates.0, 4.0, "{direction}");
    assert_ne!(default_coordinates.0, centered_coordinates.0);
    assert_ne!(default_coordinates.1, centered_coordinates.1);
    for (alignments, centered) in alignment_groups {
        let expected = if centered {
            centered_coordinates
        } else {
            default_coordinates
        };
        for alignment in alignments {
            let coordinates = parsed_button_text_coordinates(direction, Some(alignment))?;
            assert_eq!(coordinates, expected, "{direction} {alignment}");
        }
    }
    Ok(())
}

fn parsed_button_text_coordinates(
    direction: &str,
    alignment: Option<&str>,
) -> TestResult<(f32, f32)> {
    let alignment_style = match alignment {
        Some(value) => format!("align-items:{value};justify-content:{value};"),
        None => String::new(),
    };
    let mut session = start(&format!(
        "<style>html,body{{margin:0}}button{{box-sizing:border-box;width:80px;height:60px;border:1px solid;padding:2px 7px 6px 3px;font-family:Arial;font-size:18px;display:flex;flex-direction:{direction};{alignment_style}}}</style><button>ABC</button>"
    ))?;
    let layout = session.layout().map_err(to_string)?;
    assert_eq!(layout.hit_targets.len(), 1, "{}", layout.svg);
    assert_eq!(
        [layout.hit_targets[0].width, layout.hit_targets[0].height],
        [80.0, 60.0],
        "{}",
        layout.svg
    );
    Ok((
        text_x_for(&layout.svg, "ABC")?,
        text_baseline_for(&layout.svg, "ABC")?,
    ))
}
