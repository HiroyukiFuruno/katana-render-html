use super::svg_helpers::svg_text_contents;
use super::*;

#[test]
fn slide_heading_wraps_with_browser_font_shaping_at_the_declared_content_width() -> TestResult {
    let mut session = start_with_viewport(SLIDE_HEADING_DOCUMENT, 1_382, 744)?;
    let layout = session.layout().map_err(to_string)?;
    let lines = svg_text_contents(&layout.svg);

    assert_eq!(
        lines,
        [
            "LibreChat fork to MCP Hub to Code Sandbox in three layers",
            "architecture"
        ],
        "{}",
        layout.svg,
    );
    assert!(
        !layout.svg.contains(
            ">LibreChat fork to MCP Hub to Code Sandbox in three layers architecture</text>"
        ),
        "{}",
        layout.svg
    );
    Ok(())
}

#[test]
fn list_style_none_suppresses_markers_and_keeps_flex_item_children_aligned() -> TestResult {
    let mut session = start(
        r#"<ul style="list-style:none;width:280px">
<li style="display:flex;gap:14px"><span id="digit">①</span><span id="summary">Summary text</span></li>
</ul>"#,
    )?;
    let layout = session.layout().map_err(to_string)?;

    assert!(!layout.svg.contains(">•</text>"), "{}", layout.svg);
    let mut tops = Vec::new();
    for id in ["digit", "summary"] {
        let node = session
            .runtime
            .node_for_element_id(id)
            .ok_or_else(|| format!("missing {id}"))?
            .0;
        let element = layout
            .element_boxes
            .iter()
            .find(|element| element.node_id == node)
            .ok_or_else(|| format!("missing {id} box"))?;
        tops.push(element.y);
    }
    assert_eq!(tops[0], tops[1]);
    Ok(())
}

#[test]
fn nested_bold_inline_content_uses_its_own_intrinsic_flex_width() -> TestResult {
    let mut session = start(
        r#"<ul style="display:flex;flex-direction:column;gap:8px;list-style:none;width:264px">
<li style="display:flex;gap:14px"><span style="flex-shrink:0">③</span><span><b>Excel 帳票出力</b></span></li>
<li style="display:flex;gap:14px"><span style="flex-shrink:0">④</span><span><b>市場レポート・キャンペーン情報等の横断参照</b></span></li>
</ul>"#,
    )?;
    let layout = session.layout().map_err(to_string)?;
    let lines = svg_text_contents(&layout.svg);
    assert!(
        lines.contains(&"Excel 帳票出力".to_string()),
        "{lines:?}\n{}",
        layout.svg
    );
    assert!(lines.len() >= 5, "{lines:?}\n{}", layout.svg);
    let wrapped = &lines[3..];
    assert_eq!(wrapped.len(), 2, "{lines:?}\n{}", layout.svg);
    assert_eq!(
        wrapped.concat(),
        "市場レポート・キャンペーン情報等の横断参照",
        "{lines:?}\n{}",
        layout.svg
    );
    assert!(
        wrapped.iter().all(|line| line.chars().count() > 1),
        "{lines:?}\n{}",
        layout.svg
    );
    Ok(())
}

const SLIDE_HEADING_DOCUMENT: &str = r#"<style>
html, body { margin: 0; }
.slide { display: flex; flex-direction: column; width: 100vw; padding: 44px 76px 80px; box-sizing: border-box; }
h1 { margin: 0; padding: 0; }
.title {
  font-family: "Noto Sans";
  font-size: 42.842px;
  font-weight: 700;
  line-height: 55.6946px;
  letter-spacing: 0.42842px;
  font-feature-settings: "palt" 1;
}
</style>
<main class="slide"><h1 class="title">LibreChat fork to MCP Hub to Code Sandbox in three layers architecture</h1></main>"#;
