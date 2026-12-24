use super::super::super::style::CssStyle;
use crate::markdown::svg_rasterize::HtmlPaintFontRun;
use std::fmt::{Display, Formatter};

#[path = "layout_paint_text_bidi_runs.rs"]
mod bidi_runs;

pub(super) fn font_runs_markup(
    text: &str,
    style: &CssStyle,
    runs: Option<Vec<HtmlPaintFontRun>>,
    x: f32,
    adjusted_width: Option<f32>,
) -> (String, String) {
    match runs {
        None => single_run_markup(text, style, None),
        Some(runs) if runs.len() <= 1 => single_run_markup(text, style, runs.first()),
        Some(runs) => multi_run_markup(style, runs, x, adjusted_width),
    }
}

pub(super) fn single_run_markup(
    text: &str,
    style: &CssStyle,
    run: Option<&HtmlPaintFontRun>,
) -> (String, String) {
    let family_markup = run.map_or_else(|| author_family_markup(style), resolved_run_markup);
    (family_markup, super::super::super::svg::escape_xml(text))
}

pub(super) fn resolved_run_markup(run: &HtmlPaintFontRun) -> String {
    let family = resolved_family_markup(&run.family);
    if run.variations.is_empty() {
        return family;
    }
    let settings = run
        .variations
        .iter()
        .filter_map(|variation| {
            let tag = std::str::from_utf8(&variation.tag).ok()?;
            Some(format!("{} {}", CssStringLiteral(tag), variation.value))
        })
        .collect::<Vec<_>>()
        .join(", ");
    let settings = super::super::super::svg::escape_xml(&settings);
    format!("{family} font-optical-sizing=\"none\" font-variation-settings=\"{settings}\"")
}

fn resolved_family_markup(family: &str) -> String {
    let css_literal = CssStringLiteral(family);
    let serialized = format!("{css_literal}");
    format!(
        "font-family=\"{}\"",
        super::super::super::svg::escape_xml(&serialized)
    )
}

struct CssStringLiteral<'a>(&'a str);

impl Display for CssStringLiteral<'_> {
    fn fmt(&self, formatter: &mut Formatter<'_>) -> std::fmt::Result {
        cssparser::serialize_string(self.0, formatter)
    }
}

pub(super) fn multi_run_markup(
    style: &CssStyle,
    runs: Vec<HtmlPaintFontRun>,
    origin_x: f32,
    adjusted_width: Option<f32>,
) -> (String, String) {
    /* WHY: 明示xでusvgのtext chunkを分け、別faceの欠落glyphがLatin runまで置換するのを防ぐ。 */
    let mut prefix = String::new();
    let runs = bidi_runs::visual_font_runs(runs);
    let count = runs.len();
    let mut offset = 0.0;
    let content = runs
        .into_iter()
        .enumerate()
        .map(|(index, run)| {
            let start = offset;
            let x = origin_x + start;
            // usvg は x を持つ各 tspan を独立に組む。次の起点と行末までの実測幅を渡す。
            if index + 1 < count {
                prefix.push_str(&run.text);
                offset = super::super::super::text_metrics::text_width_at_inline_end(
                    &prefix, style, false,
                ) + style.letter_spacing;
            } else if let Some(width) = adjusted_width {
                offset = width;
            }
            let length = adjusted_width
                .map(|_| offset - start)
                .filter(|width| width.is_finite() && *width > 0.0)
                .map_or_else(String::new, super::text_length);
            format!(
                "<tspan x=\"{x}\" {}{length}>{}</tspan>",
                resolved_run_markup(&run),
                super::super::super::svg::escape_xml(&run.text)
            )
        })
        .collect::<String>();
    (author_family_markup(style), content)
}

fn author_family_markup(style: &CssStyle) -> String {
    format!(
        "font-family=\"{}\"",
        super::super::super::svg::escape_xml(style.used_font_family())
    )
}
