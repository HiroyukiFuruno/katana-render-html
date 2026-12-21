use super::*;
use crate::renderer::backends::html_document::HtmlDocument;
use crate::renderer::backends::html_interactive::layout::HtmlLayoutRenderer;
use std::collections::HashMap;

const TABLE: &str = r##"<!doctype html><body style="margin:0"><div style="width:200px;height:100px"><table border="1" width="100%" height="100%" style="border-collapse:collapse"><tr><th id="a" width="4%" bgcolor="#ff0000">A</th><th id="b" width="12%" bgcolor="#00ff00">B</th><th>C</th></tr></table></div></body>"##;

#[test]
fn static_table_layout_resolves_legacy_percent_columns_and_height() -> Result<(), String> {
    assert_geometry(TABLE)?;
    let english = TABLE.replace("<body", "<body lang=\"en\"");
    let first = assert_geometry(&english)?;
    assert!((first - 14.5625).abs() < 0.75, "{first}");
    #[cfg(target_os = "macos")]
    {
        let japanese = TABLE.replace("<body", "<body lang=\"ja\"");
        let localized = assert_geometry(&japanese)?;
        assert!((localized - 15.9375).abs() < 0.75, "{localized}");
    }
    Ok(())
}

fn assert_geometry(html: &str) -> Result<f32, String> {
    let viewport = HtmlBrowserViewport::new(200, 100, 1.0).map_err(|error| error.to_string())?;
    let svg = SvgRasterizeOps::with_html_font_render_scope(|| {
        StaticHtmlFragmentRenderer::render(html, viewport)
    })?;
    let document = roxmltree::Document::parse(&svg).map_err(|error| error.to_string())?;
    let mut cells = table_geometry_cells(&document);
    cells.sort_by(|left, right| left.1.total_cmp(&right.1));
    assert_eq!(cells.len(), 2);
    assert_eq!(cells[0].0, "#ff0000");
    assert_eq!(cells[1].0, "#00ff00");
    let mut dom = HtmlDocument::parse(html);
    let nodes = dom.interactive_nodes_with_styles(&HashMap::new());
    let layout = HtmlLayoutRenderer::render(&nodes, viewport, 0.0, &HashMap::new(), None)?;
    let mut first = 0.0;
    for (id, cell) in ["a", "b"].into_iter().zip(&cells) {
        let node_id = dom.get_element_by_id(id).ok_or("missing header")?;
        let track = layout
            .element_boxes
            .iter()
            .find(|b| b.node_id == node_id)
            .ok_or("missing track")?;
        if id == "a" {
            first = track.width;
            assert!((track.x - 0.5).abs() < 0.01);
        } else {
            assert!((track.x - (first + 0.5)).abs() < 0.01);
            assert!((track.width - 23.875).abs() < 0.01, "{}", track.width);
        }
        // DOM は罫線の中心まで。塗りは両端に半幅ずつ足し、画素へ丸める。
        let x = (track.x - 0.5).round();
        assert_eq!(cell.1, x);
        assert_eq!(cell.2, (track.x + track.width + 0.5).round() - x);
        assert!((cell.3 - 100.0).abs() < 0.01);
        assert!((track.height - 99.0).abs() < 0.01);
    }
    Ok(first)
}

fn table_geometry_cells<'a>(
    document: &'a roxmltree::Document<'a>,
) -> Vec<(&'a str, f32, f32, f32)> {
    document
        .descendants()
        .filter_map(|node| {
            let fill = node.attribute("fill")?;
            let color = matches!(fill, "#ff0000" | "#00ff00").then_some(fill)?;
            Some((
                color,
                node.attribute("x")?.parse::<f32>().ok()?,
                node.attribute("width")?.parse::<f32>().ok()?,
                node.attribute("height")?.parse::<f32>().ok()?,
            ))
        })
        .collect()
}
