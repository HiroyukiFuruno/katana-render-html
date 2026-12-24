use super::svg_helpers::rect_y_for_fill;
use super::*;

#[test]
fn positive_z_index_paints_positioned_content_above_later_normal_flow() -> TestResult {
    let mut session = start(
        r#"<div style="position:fixed;inset:0;height:3px;background:#2457d6;z-index:900"></div>
<main style="height:120px;background:#f4f5f7"></main>"#,
    )?;
    let layout = session.layout().map_err(to_string)?;

    let normal = layout
        .svg
        .find(r##"fill="#f4f5f7""##)
        .ok_or_else(|| format!("missing normal layer: {}", layout.svg))?;
    let overlay = layout
        .svg
        .find(r##"fill="#2457d6""##)
        .ok_or_else(|| format!("missing positioned layer: {}", layout.svg))?;
    assert!(overlay > normal, "{}", layout.svg);
    Ok(())
}

#[test]
fn flex_wrap_honors_item_min_width() -> TestResult {
    let mut session = start(
        r#"<main style="display:flex;flex-wrap:wrap;gap:10px;width:280px">
<section style="flex:1;min-width:220px;height:30px;background:#ef4444"></section>
<section style="flex:1;min-width:220px;height:30px;background:#3b82f6"></section>
</main>"#,
    )?;
    let layout = session.layout().map_err(to_string)?;

    let first_y = rect_y_for_fill(&layout.svg, "#ef4444")?;
    let second_y = rect_y_for_fill(&layout.svg, "#3b82f6")?;
    assert!(second_y >= first_y + 40.0, "{}", layout.svg);
    Ok(())
}

#[test]
fn block_children_inside_flex_column_keep_the_assigned_content_width() -> TestResult {
    let mut session = start(
        r#"<main style="display:flex;flex-direction:column;width:280px">
<section style="padding:20px 24px;border:1px solid #dddddd;border-left:4px solid #2457d6">
<div style="font-size:22px;font-weight:700;margin-bottom:10px">ゴール</div>
<div style="font-size:20px">自然言語で横断分析する</div>
</section>
</main>"#,
    )?;
    let layout = session.layout().map_err(to_string)?;

    assert!(layout.svg.contains(">ゴール</text>"), "{}", layout.svg);
    assert!(!layout.svg.contains(">ゴ</text>"), "{}", layout.svg);
    Ok(())
}

#[test]
fn flex_figure_constrains_an_image_to_its_assigned_content_height() -> TestResult {
    let mut session = start(
        r#"<style>
body { margin: 0; }
.slide-body { display: flex; flex-direction: column; width: 200px; height: 100px; }
.fig { flex: 1; min-height: 0; display: flex; flex-direction: column; align-items: center; justify-content: center; padding: 10px; }
.fig-img { max-width: 100%; max-height: 100%; }
</style>
<div class="slide-body"><div class="fig"><img class="fig-img" src="data:image/png;base64,iVBORw0KGgoAAAANSUhEUgAAAGQAAABiAQAAAACOwEvkAAAAGUlEQVQ4y2P4jwQ+MIzyRnmjvFHeKI8KPAAhJu+FXHMNjwAAAABJRU5ErkJggg=="></div></div>"#,
    )?;
    let layout = session.layout().map_err(to_string)?;

    let (width, height) = first_image_dimensions(&layout.svg)?;
    assert!((height - 80.0).abs() < 0.001, "{}", layout.svg);
    assert!((width / height - 100.0 / 98.0).abs() < 0.00001);
    Ok(())
}

#[test]
fn flex_auto_min_height_keeps_heading_and_margin_outside_flexible_content() -> TestResult {
    let mut session = start(FLEX_AUTO_MIN_HEIGHT_DOCUMENT)?;
    let nodes = session
        .runtime
        .interactive_nodes_at_width(320.0)
        .map_err(to_string)?;
    let heading_style = heading_style(&nodes).ok_or_else(|| "missing heading style".to_string())?;
    assert!(heading_style.contains("margin-top: 0"), "{heading_style}");
    assert!(
        heading_style.contains("margin-bottom: 20px"),
        "{heading_style}"
    );
    let layout = session.layout().map_err(to_string)?;

    assert_eq!(
        rect_y_for_fill(&layout.svg, "#2457d6")?,
        0.0,
        "{}",
        layout.svg
    );
    assert!(
        rect_y_for_fill(&layout.svg, "#ef4444")? >= 60.0,
        "{}",
        layout.svg
    );
    Ok(())
}

const FLEX_AUTO_MIN_HEIGHT_DOCUMENT: &str = r#"<style>
body { margin: 0; }
h1 { margin: 0; padding: 0; }
.column { display: flex; flex-direction: column; width: 200px; height: 120px; }
.heading { font-size: 32px; line-height: 40px; margin-bottom: 20px; background: #2457d6; }
.content { flex: 1; min-height: 0; background: #ef4444; }
</style>
<main class="column"><h1 class="heading">Title</h1><div class="content"></div></main>"#;

fn heading_style(nodes: &[HtmlDocumentNode]) -> Option<&str> {
    nodes.iter().find_map(|node| match node {
        HtmlDocumentNode::Element {
            tag,
            attributes,
            children,
            ..
        } => {
            if tag == "h1" {
                attributes
                    .iter()
                    .find(|(name, _)| name == "style")
                    .map(|(_, value)| value.as_str())
            } else {
                heading_style(children)
            }
        }
        HtmlDocumentNode::Text(_) => None,
    })
}

fn first_image_dimensions(svg: &str) -> TestResult<(f32, f32)> {
    let document = xmltree::Element::parse(svg.as_bytes()).map_err(to_string)?;
    let image = document
        .get_child("image")
        .ok_or_else(|| "missing image".to_string())?;
    let width = image
        .attributes
        .get("width")
        .ok_or("missing width")?
        .parse::<f32>()
        .map_err(to_string)?;
    let height = image
        .attributes
        .get("height")
        .ok_or("missing height")?
        .parse::<f32>()
        .map_err(to_string)?;
    Ok((width, height))
}
