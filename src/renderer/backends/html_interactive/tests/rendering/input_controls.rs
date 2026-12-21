use super::*;

#[test]
fn empty_text_input_paints_its_placeholder() -> TestResult {
    let mut session = start(
        r#"<style>html, body { margin: 0; }</style><input placeholder="What needs to be done?">"#,
    )?;
    let layout = session.layout().map_err(to_string)?;

    assert!(
        layout.svg.contains("What needs to be done?"),
        "{}",
        layout.svg
    );
    Ok(())
}

#[test]
fn positioned_input_reserves_no_space_on_the_text_line() -> TestResult {
    for position in ["absolute", "fixed"] {
        let mut session = start(&format!(
            "<style>html,body{{margin:0}}div{{position:relative;line-height:36px}}input{{position:{position};top:0;left:80px;width:30px;height:16px}}</style><div id=host><input type=checkbox>Task</div>"
        ))?;
        let host = element_box_for_id(&mut session, "host")?;
        let layout = session.layout().map_err(to_string)?;
        assert_eq!(
            super::svg_helpers::text_x_for(&layout.svg, "Task")?,
            0.0,
            "{position}"
        );
        assert_eq!(host.height, 36.0, "{position}");
    }
    Ok(())
}

#[test]
fn script_cleared_input_value_replaces_the_host_edit_cache_with_its_placeholder() -> TestResult {
    let mut session = start(
        r#"<input id=field value=initial placeholder=Ready><script>document.getElementById('field').value='';</script>"#,
    )?;
    let layout = session.layout().map_err(to_string)?;

    assert!(layout.svg.contains("Ready"), "{}", layout.svg);
    assert!(!layout.svg.contains(">initial<"), "{}", layout.svg);
    Ok(())
}

#[test]
fn inner_html_fragments_do_not_insert_viewport_height_wrappers() -> TestResult {
    let mut session = start(
        r#"<style>
html, body { margin: 0; }
ul { margin: 0; padding: 0; list-style: none; }
li { position: relative; }
li label { display: block; padding: 10px; }
</style>
<main><ul id=list></ul><footer id=footer>Footer</footer></main>
<script>document.getElementById('list').innerHTML = '<li id="item"><label>Task</label></li>';</script>"#,
    )?;
    let item = element_box_for_id(&mut session, "item")?;
    let footer = element_box_for_id(&mut session, "footer")?;

    assert!(item.height < 100.0, "{item:?}");
    assert!(footer.y < 100.0, "item={item:?} footer={footer:?}");
    Ok(())
}

#[test]
fn absolute_checkbox_with_vertical_auto_margins_centers_in_its_relative_container() -> TestResult {
    let mut session = start(
        r#"<style>html, body { margin: 0; } #host { position: relative; width: 100px; height: 60px; } #choice { position: absolute; top: 0; bottom: 0; width: 20px; height: auto; margin: auto 0; }</style><div id=host><input id=choice type=checkbox></div>"#,
    )?;
    let node_id = session
        .runtime
        .node_for_element_id("choice")
        .ok_or_else(|| "choice node is missing".to_string())?
        .0;
    let element = session
        .element_boxes
        .iter()
        .find(|element| element.node_id == node_id)
        .ok_or_else(|| "choice layout box is missing".to_string())?;

    assert!((element.y - 0.0).abs() < 0.01, "{element:?}");
    assert!((element.width - 20.0).abs() < 0.01, "{element:?}");
    assert!((element.height - 60.0).abs() < 0.01, "{element:?}");
    Ok(())
}

#[test]
fn absolute_checkbox_centers_in_an_auto_height_relative_container() -> TestResult {
    let mut session = start(
        r#"<style>
html, body { margin: 0; }
#host { position: relative; width: 100px; }
#host label { display: block; padding: 20px 0; line-height: 20px; }
#choice { position: absolute; top: 0; bottom: 0; width: 20px; height: auto; margin: auto 0; }
</style><div id=host><input id=choice type=checkbox><label>Task</label></div>"#,
    )?;
    let host = element_box_for_id(&mut session, "host")?;
    let choice = element_box_for_id(&mut session, "choice")?;

    assert!((host.height - 60.0).abs() < 0.01, "{host:?}");
    assert!(
        (choice.y - (host.y + (host.height - choice.height) / 2.0)).abs() < 0.01,
        "host={host:?} choice={choice:?}"
    );
    Ok(())
}
