use super::{CssStyle, SvgRasterizeOps};

#[test]
fn fallback_only_line_retains_primary_ascent_and_descent() -> Result<(), String> {
    let style = CssStyle::from_element(
        "p",
        &[("style".into(), "font: bold 32px system-ui".into())],
        &CssStyle::browser_default(),
    );
    let text = "入力状態";
    let raw = SvgRasterizeOps::html_line_metrics_for_style(text, style.line_metric_style(text))
        .ok_or("missing fallback metrics")?;
    let base = SvgRasterizeOps::html_line_metrics_for_style(" ", style.raster_font_style())
        .ok_or("missing primary metrics")?;
    let expected = (base.0.max(raw.0), base.1.max(raw.1));
    assert_eq!(style.glyph_metrics(text), Some(raw));
    assert_eq!(style.line_metrics(text), Some(expected));
    assert_eq!(style.line_baseline(text), Some(expected.0));
    let mut fixed = style;
    fixed.normal_line_height = false;
    assert_eq!(fixed.glyph_metrics(text), Some(raw));
    assert_eq!(fixed.line_metrics(text), Some(raw));
    assert_eq!(fixed.line_metrics(""), None);
    Ok(())
}
