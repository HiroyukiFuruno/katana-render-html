use super::super::style::CssStyle;
use crate::markdown::svg_rasterize::HtmlPaintFontRun;
use crate::markdown::svg_rasterize::SvgRasterizeOps;
use std::collections::HashMap;

#[path = "layout_paint_text_font_runs.rs"]
mod font_runs;
use font_runs::font_runs_markup;
#[path = "layout_paint_text_origin.rs"]
mod origin;
pub(in super::super) use origin::TextOrigin;

#[cfg(test)]
use font_runs::{multi_run_markup, resolved_run_markup, single_run_markup};

/* WHY: 同一行の再描画でfallback走査を繰り返さず、入力数に応じたメモリ増加を制限する。 */
const MAX_CACHED_FONT_MARKUPS: usize = 4096;
const MAX_CACHED_FONT_MARKUP_BYTES: usize = 4 * 1024 * 1024;

#[derive(Clone, Debug, Eq, Hash, PartialEq)]
struct FontMarkupKey {
    text: String,
    font_family: String,
    language: Option<String>,
    font_weight: u16,
    italic: bool,
    x: u32,
    upright: bool,
    font_size: u32,
    letter_spacing: u32,
    features: Option<String>,
    adjusted_width: Option<u32>,
}

#[derive(Clone, Debug, PartialEq)]
pub(in super::super) struct PaintedText {
    pub(in super::super) x: f32,
    pub(in super::super) attributes: String,
    pub(in super::super) content: String,
}

#[derive(Default)]
pub(crate) struct FontMarkupCache {
    entries: HashMap<FontMarkupKey, PaintedText>,
    retained_bytes: usize,
}

impl FontMarkupCache {
    pub(in super::super) fn font_markup_at(
        &mut self,
        text: &str,
        style: &CssStyle,
        origin: TextOrigin,
        adjusted_width: Option<f32>,
    ) -> PaintedText {
        let key = FontMarkupKey {
            text: text.to_string(),
            font_family: style.used_font_family().to_owned(),
            language: style.effective_font_language().map(str::to_owned),
            font_weight: style.font_weight,
            italic: style.italic,
            x: origin.x().to_bits(),
            upright: matches!(origin, TextOrigin::Upright(_)),
            font_size: style.font_size.to_bits(),
            letter_spacing: style.letter_spacing.to_bits(),
            features: style.font_feature_settings.clone(),
            adjusted_width: adjusted_width.map(f32::to_bits),
        };
        if let Some(markup) = self.entries.get(&key).cloned() {
            return markup;
        }
        let markup = resolved_font_markup(text, style, origin, adjusted_width);
        self.cache_markup(key, markup.clone());
        markup
    }

    fn cache_markup(&mut self, key: FontMarkupKey, markup: PaintedText) {
        let bytes = retained_markup_bytes(&key, &markup);
        if bytes > MAX_CACHED_FONT_MARKUP_BYTES {
            return;
        }
        while let Some((evicted_key, evicted_bytes)) = self
            .entries
            .iter()
            .next()
            .map(|(key, value)| (key.clone(), retained_markup_bytes(key, value)))
        {
            if self.entries.len() < MAX_CACHED_FONT_MARKUPS
                && self.retained_bytes + bytes <= MAX_CACHED_FONT_MARKUP_BYTES
            {
                break;
            }
            /* WHY: keyは同じmapの直前のentryから取得し、容量はclone前の実体で測る。 */
            let _ = self.entries.remove(&evicted_key);
            self.retained_bytes -= evicted_bytes;
        }
        self.retained_bytes += bytes;
        self.entries.insert(key, markup);
    }
}

fn retained_markup_bytes(key: &FontMarkupKey, markup: &PaintedText) -> usize {
    key.text.capacity()
        + key.font_family.capacity()
        + key.language.as_ref().map_or(0, String::capacity)
        + key.features.as_ref().map_or(0, String::capacity)
        + markup.attributes.capacity()
        + markup.content.capacity()
}

pub(in super::super) fn text_length(width: f32) -> String {
    format!(r#" textLength="{width}" lengthAdjust="spacingAndGlyphs""#)
}

fn resolved_font_markup(
    text: &str,
    style: &CssStyle,
    origin: TextOrigin,
    adjusted_width: Option<f32>,
) -> PaintedText {
    let runs = SvgRasterizeOps::html_text_paint_runs(text, style.raster_font_style());
    #[cfg(all(test, target_os = "macos"))]
    let run_families = runs.as_ref().map(|runs| {
        runs.iter()
            .map(|run| run.family.clone())
            .collect::<Vec<_>>()
    });
    let x = origin.paint_x(style, runs.as_deref());
    let (attributes, content) = font_runs_markup(text, style, runs, x, adjusted_width);
    #[cfg(all(test, target_os = "macos"))]
    SvgRasterizeOps::record_actual_html_font_markup(
        style.used_font_family(),
        style.font_weight,
        run_families.as_deref(),
        &attributes,
    );
    PaintedText {
        x,
        attributes,
        content,
    }
}

#[cfg(test)]
#[path = "layout_paint_font_cache_tests.rs"]
mod cache_tests;
#[cfg(test)]
#[path = "layout_paint_run_width_tests.rs"]
mod run_width_tests;
#[cfg(test)]
#[path = "layout_paint_font_markup_tests.rs"]
mod tests;
