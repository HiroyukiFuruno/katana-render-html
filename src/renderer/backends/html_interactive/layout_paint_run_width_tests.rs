use super::CssStyle;
use crate::markdown::svg_rasterize::HtmlPaintFontRun;

const ORIGIN_X: f32 = 17.25;
const ADJUSTED_WIDTH: f32 = 240.0;

#[test]
fn adjusted_width_is_split_at_measured_font_run_origins() -> Result<(), String> {
    let style = CssStyle::browser_default();
    let runs = test_runs();
    let expected_x = expected_origins(&style, &runs);
    let (_, content) = super::multi_run_markup(&style, runs, ORIGIN_X, Some(ADJUSTED_WIDTH));
    let svg = format!("<svg><text>{content}</text></svg>");
    let document = roxmltree::Document::parse(&svg).map_err(|error| error.to_string())?;
    let tspans = document
        .descendants()
        .filter(|node| node.has_tag_name("tspan"))
        .collect::<Vec<_>>();
    assert_eq!(tspans.len(), 3);
    for (index, tspan) in tspans.iter().enumerate() {
        let x = attribute_f32(tspan, "x")?;
        assert!(
            (x - expected_x[index]).abs() < 0.001,
            "{x} != {:?}",
            expected_x
        );
        let length = attribute_f32(tspan, "textLength")?;
        let end = if index + 1 < expected_x.len() {
            expected_x[index + 1]
        } else {
            ORIGIN_X + ADJUSTED_WIDTH
        };
        assert!(length > 0.0);
        assert!(
            (length - (end - x)).abs() < 0.001,
            "{length} != {end} - {x}"
        );
        assert_eq!(tspan.attribute("lengthAdjust"), Some("spacingAndGlyphs"));
    }
    Ok(())
}

#[test]
fn absent_adjusted_width_leaves_run_lengths_unset() -> Result<(), String> {
    let style = CssStyle::browser_default();
    let (_, content) = super::multi_run_markup(&style, test_runs(), ORIGIN_X, None);
    let svg = format!("<svg><text>{content}</text></svg>");
    let document = roxmltree::Document::parse(&svg).map_err(|error| error.to_string())?;
    let tspans = document
        .descendants()
        .filter(|node| node.has_tag_name("tspan"))
        .collect::<Vec<_>>();
    assert_eq!(tspans.len(), 3);
    assert!(
        tspans
            .iter()
            .all(|tspan| tspan.attribute("textLength").is_none())
    );
    assert!(
        tspans
            .iter()
            .all(|tspan| tspan.attribute("lengthAdjust").is_none())
    );
    Ok(())
}

fn test_runs() -> Vec<HtmlPaintFontRun> {
    vec![
        HtmlPaintFontRun::plain("Latin Face".to_string(), "AB".to_string()),
        HtmlPaintFontRun::plain("Japanese Face".to_string(), "日本".to_string()),
        HtmlPaintFontRun::plain("English Face".to_string(), "CD".to_string()),
    ]
}

fn expected_origins(style: &CssStyle, runs: &[HtmlPaintFontRun]) -> [f32; 3] {
    let mut prefix = String::new();
    let mut origins = [0.0; 3];
    for (index, run) in runs.iter().enumerate() {
        origins[index] = ORIGIN_X
            + if prefix.is_empty() {
                0.0
            } else {
                super::super::super::text_metrics::text_width_at_inline_end(&prefix, style, false)
                    + style.letter_spacing
            };
        prefix.push_str(&run.text);
    }
    origins
}

fn attribute_f32(node: &roxmltree::Node<'_, '_>, name: &str) -> Result<f32, String> {
    node.attribute(name)
        .ok_or_else(|| format!("missing {name}"))?
        .parse::<f32>()
        .map_err(|error| format!("invalid {name}: {error}"))
}
