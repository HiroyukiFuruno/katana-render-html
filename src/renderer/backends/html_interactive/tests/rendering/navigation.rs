use super::svg_helpers::{svg_text_contents, text_baseline_for};
use super::*;

#[test]
fn nested_flex_intrinsic_width_keeps_page_indicator_inline_with_appendix_tag() -> TestResult {
    let mut session = start(
        r#"<main style="display:flex;justify-content:space-between;width:300px">
<div style="display:flex;align-items:center;gap:4px">
<button style="box-sizing:border-box;width:40px">‹</button>
<button style="box-sizing:border-box;width:40px">›</button>
<span><b>12</b> / <span>14</span></span>
<span style="display:inline-flex;padding:3px 6px">APPENDIX</span>
</div>
<div>Hint</div>
</main>"#,
    )?;
    let layout = session.layout().map_err(to_string)?;

    let current_y = text_baseline_for(&layout.svg, "12")?;
    assert_eq!(
        text_baseline_for(&layout.svg, "/")?,
        current_y,
        "{}",
        layout.svg
    );
    assert_eq!(
        text_baseline_for(&layout.svg, "14")?,
        current_y,
        "{}",
        layout.svg
    );
    Ok(())
}

#[test]
fn fixed_slideshow_navigation_keeps_page_indicator_on_one_line() -> TestResult {
    let mut session = start_with_viewport(FIXED_SLIDESHOW_NAVIGATION_DOCUMENT, 1_382, 744)?;
    let layout = session.layout().map_err(to_string)?;

    let current_y = text_baseline_for(&layout.svg, "4")?;
    assert_eq!(
        text_baseline_for(&layout.svg, "/")?,
        current_y,
        "{}",
        layout.svg
    );
    assert_eq!(
        text_baseline_for(&layout.svg, "14")?,
        current_y,
        "{}",
        layout.svg
    );
    Ok(())
}

#[test]
fn markerless_flex_list_applies_its_declared_column_gap() -> TestResult {
    let mut session = start(
        r#"<ul style="list-style:none;display:flex;flex-direction:column;gap:16px;margin:0;padding:0;font-size:20px;line-height:30px">
<li>First row</li><li>Second row</li>
</ul>"#,
    )?;
    let layout = session.layout().map_err(to_string)?;

    let first_y = text_baseline_for(&layout.svg, "First row")?;
    let second_y = text_baseline_for(&layout.svg, "Second row")?;
    assert!((second_y - first_y - 46.0).abs() < 0.01, "{}", layout.svg);
    Ok(())
}

#[test]
fn anonymous_flex_text_uses_its_intrinsic_width_when_space_is_available() -> TestResult {
    let mut session = start(
        r#"<div style="display:flex;align-items:baseline;gap:10px;width:300px;font-size:16px;font-family:Noto Sans,sans-serif">
<span style="font-size:20px">①</span>OSS fork の upstream 追従運用
</div>"#,
    )?;
    let layout = session.layout().map_err(to_string)?;

    let contents = svg_text_contents(&layout.svg).join("");
    assert!(
        contents.contains("OSS fork の upstream 追従運用")
            && layout.svg.matches("<tspan x=").count() >= 2,
        "{}",
        layout.svg
    );
    Ok(())
}

const FIXED_SLIDESHOW_NAVIGATION_DOCUMENT: &str = r#"<style>
html, body { margin: 0; }
.nav-bar {
  position: fixed; left: 0; right: 0; bottom: 0; height: 60px;
  display: flex; align-items: center; justify-content: space-between;
  padding: 0 28px; font-family: Arial, sans-serif;
}
.nav-left, .nav-right { display: flex; align-items: center; gap: 12px; }
.nav-bar button {
  box-sizing: border-box; width: 40px; height: 40px;
  display: flex; align-items: center; justify-content: center;
}
.page-indicator { font-size: 15px; letter-spacing: 0.02em; }
.page-indicator b { font-weight: 700; }
.appendix-tag { display: none; }
.hint { font-size: 13px; }
</style>
<div class="nav-bar">
  <div class="nav-left">
    <button>‹</button><button>›</button>
    <span class="page-indicator"><b>4</b> / <span>14</span></span>
    <span class="appendix-tag">APPENDIX</span>
  </div>
  <div class="nav-right"><span class="hint">← → でページ送り ／ Home・End で先頭・末尾 ／ 図はクリックで拡大</span></div>
</div>"#;
