use super::super::super::html_browser::HtmlBrowserSource;
use super::super::super::html_browser::HtmlBrowserViewport;
use super::super::session::HtmlInteractiveSession;
use super::super::tests::test_error;
fn start_public_session(html: &str) -> Result<HtmlInteractiveSession, String> {
    let source =
        HtmlBrowserSource::new(html, "https://example.test/index.html").map_err(test_error)?;
    let viewport = HtmlBrowserViewport::new(320, 200, 1.0).map_err(test_error)?;
    HtmlInteractiveSession::start(source, viewport).map_err(test_error)
}

fn anchor_height(session: &mut HtmlInteractiveSession, id: &str) -> Result<f32, String> {
    let node_id = session
        .runtime
        .node_for_element_id(id)
        .ok_or(format!("{id} anchor node missing"))?
        .0;
    session
        .hit_targets
        .iter()
        .find(|target| target.node_id == node_id)
        .map(|target| target.height)
        .ok_or(format!("{id} anchor hit target missing"))
}

fn anchor_width(session: &mut HtmlInteractiveSession, id: &str) -> Result<f32, String> {
    let node_id = session
        .runtime
        .node_for_element_id(id)
        .ok_or(format!("{id} anchor node missing"))?
        .0;
    session
        .hit_targets
        .iter()
        .find(|target| target.node_id == node_id)
        .map(|target| target.width)
        .ok_or(format!("{id} anchor hit target missing"))
}

fn assert_anchor_br_line_heights(html: &str) -> Result<(), String> {
    start_public_session(html).and_then(|mut session| {
        assert_eq!(anchor_height(&mut session, "only")?, 20.0);
        assert_eq!(anchor_height(&mut session, "one")?, 20.0);
        assert_eq!(anchor_height(&mut session, "two")?, 40.0);
        assert_eq!(anchor_height(&mut session, "one-two")?, 40.0);
        assert_eq!(anchor_height(&mut session, "after")?, 20.0);
        Ok(())
    })
}

#[test]
fn public_empty_block_anchor_keeps_css_box_geometry() -> Result<(), String> {
    start_public_session(
        r#"<main><a id="empty" href="/empty" style="display:block;box-sizing:border-box;padding:9px 10px;line-height:24px;min-height:50px"></a></main>"#,
    )
    .and_then(|mut session| {
        assert_eq!(anchor_height(&mut session, "empty")?, 50.0);
        Ok(())
    })
}

#[test]
fn public_empty_block_anchor_padding_and_border_form_line_box() -> Result<(), String> {
    start_public_session(
        r#"<main><a id="empty" href="/empty" style="display:block;padding:9px 10px;border:2px solid red;line-height:24px"></a></main>"#,
    )
    .and_then(|mut session| {
        assert_eq!(anchor_height(&mut session, "empty")?, 22.0);
        Ok(())
    })
}

#[test]
fn public_anchor_trailing_newline_collapses_in_normal_flow() -> Result<(), String> {
    start_public_session(
        "<main><a id='one' href='/one' style='display:block;line-height:20px'>one</a><a id='two' href='/two' style='display:block;line-height:20px'>two\n</a><a id='three' href='/three' style='display:block;line-height:20px;white-space:nowrap'>three</a><a id='four' href='/four' style='display:block;line-height:20px;white-space:nowrap'>four\n</a></main>",
    )
    .and_then(|mut session| {
        assert_eq!(
            anchor_height(&mut session, "two")?,
            anchor_height(&mut session, "one")?,
            "normal white-space must collapse trailing newline"
        );
        assert_eq!(
            anchor_height(&mut session, "four")?,
            anchor_height(&mut session, "three")?
        );
        Ok(())
    })
}

#[test]
fn public_anchor_br_keeps_explicit_line_break() -> Result<(), String> {
    start_public_session(
        "<main><a id='source' href='/source' style='display:block;line-height:20px'>one\ntwo</a><a id='br' href='/br' style='display:block;line-height:20px'>one<br>two</a></main>",
    )
    .and_then(|mut session| {
        assert!(anchor_height(&mut session, "br")? > anchor_height(&mut session, "source")?);
        Ok(())
    })
}

#[test]
fn public_anchor_br_does_not_add_phantom_trailing_line() -> Result<(), String> {
    assert_anchor_br_line_heights(
        "<main><a id='only' href='/only' style='display:block;line-height:20px'><br></a><a id='one' href='/one' style='display:block;line-height:20px'>one<br></a><a id='two' href='/two' style='display:block;line-height:20px'><br><br></a><a id='one-two' href='/one-two' style='display:block;line-height:20px'>one<br>two</a><a id='after' href='/after' style='display:block;line-height:20px'>one<br> \n</a></main>",
    )
}

#[test]
fn public_nowrap_anchor_br_does_not_add_phantom_trailing_line() -> Result<(), String> {
    assert_anchor_br_line_heights(
        "<main><a id='only' href='/only' style='display:block;line-height:20px;white-space:nowrap'><br></a><a id='one' href='/one' style='display:block;line-height:20px;white-space:nowrap'>one<br></a><a id='two' href='/two' style='display:block;line-height:20px;white-space:nowrap'><br><br></a><a id='one-two' href='/one-two' style='display:block;line-height:20px;white-space:nowrap'>one<br>two</a><a id='after' href='/after' style='display:block;line-height:20px;white-space:nowrap'>one<br> \n</a></main>",
    )
}

#[test]
fn public_anchor_br_preserves_mixed_text_and_nbsp() -> Result<(), String> {
    start_public_session(
        "<main><a id='mixed' href='/mixed' style='display:block;line-height:20px'>one\n two<br>three\n four</a><a id='mixed-nowrap' href='/mixed-nowrap' style='display:block;line-height:20px;white-space:nowrap'>one\n two<br>three\n four</a><a id='nbsp' href='/nbsp' style='display:inline-block;line-height:20px'>one&nbsp;&nbsp;two</a><a id='space' href='/space' style='display:inline-block;line-height:20px'>one  two</a></main>",
    )
    .and_then(|mut session| {
        assert_eq!(anchor_height(&mut session, "mixed")?, 40.0);
        assert_eq!(anchor_height(&mut session, "mixed-nowrap")?, 40.0);
        assert!(anchor_width(&mut session, "nbsp")? > anchor_width(&mut session, "space")?);
        Ok(())
    })
}

#[test]
fn public_nested_anchor_text_preserves_br_and_nbsp() -> Result<(), String> {
    start_public_session(
        "<main>\
        <div><a id='flat' href='/flat' style='display:inline-block;line-height:20px'>alpha beta<br>gamma&nbsp;&nbsp;delta</a></div>\
        <div><a id='nested' href='/nested' style='display:inline-block;line-height:20px'><span>alpha \n</span><span> beta</span><span><br></span><span>gamma&nbsp;&nbsp;delta</span></a></div>\
        <div><a id='first-line' href='/first-line' style='display:inline-block;line-height:20px'>alpha beta</a></div>\
        <div><a id='nested-nbsp' href='/nested-nbsp' style='display:inline-block;line-height:20px'><span>gamma&nbsp;&nbsp;delta</span></a></div>\
        <div><a id='nested-space' href='/nested-space' style='display:inline-block;line-height:20px'><span>gamma  delta</span></a></div>\
        <div><a id='flat-nowrap' href='/flat-nowrap' style='display:inline-block;line-height:20px;white-space:nowrap'>alpha beta<br>gamma&nbsp;&nbsp;delta</a></div>\
        <div><a id='nested-nowrap' href='/nested-nowrap' style='display:inline-block;line-height:20px;white-space:nowrap'><span>alpha \n</span><span> beta</span><span><br></span><span>gamma&nbsp;&nbsp;delta</span></a></div>\
        </main>",
    )
    .and_then(|mut session| assert_nested_link_intrinsic_widths(&mut session))
}

fn assert_nested_link_intrinsic_widths(session: &mut HtmlInteractiveSession) -> Result<(), String> {
    let first = anchor_width(session, "first-line")?;
    let second = anchor_width(session, "nested-nbsp")?;
    let expected = first.max(second);
    for id in ["nested", "flat", "nested-nowrap", "flat-nowrap"] {
        assert_eq!(anchor_height(session, id)?, 40.0);
        assert_eq!(anchor_width(session, id)?, expected);
    }
    assert!(second > anchor_width(session, "nested-space")?);
    Ok(())
}

#[test]
fn anchor_helpers_report_missing_nodes_and_hit_targets() -> Result<(), String> {
    let mut session = start_public_session("<a id=link href='#end'>link</a>")?;
    assert_eq!(
        anchor_height(&mut session, "absent").err(),
        Some("absent anchor node missing".to_string())
    );
    assert_eq!(
        anchor_width(&mut session, "absent").err(),
        Some("absent anchor node missing".to_string())
    );
    session.hit_targets.clear();
    assert_eq!(
        anchor_height(&mut session, "link").err(),
        Some("link anchor hit target missing".to_string())
    );
    assert_eq!(
        anchor_width(&mut session, "link").err(),
        Some("link anchor hit target missing".to_string())
    );
    Ok(())
}
