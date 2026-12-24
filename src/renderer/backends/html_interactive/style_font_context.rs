use super::CssStyle;
use crate::markdown::svg_rasterize::{HtmlFontStyle, SvgRasterizeOps};
use std::sync::Arc;

#[derive(Clone, Debug, Default)]
pub(in crate::renderer::backends::html_interactive) struct FontContext {
    family_specified: bool,
    localized_family: Option<Arc<str>>,
    control_fallback: Option<Arc<str>>,
    language: Option<Arc<str>>,
}

impl CssStyle {
    pub(in crate::renderer::backends::html_interactive) fn used_font_family(&self) -> &str {
        self.font_context
            .localized_family
            .as_deref()
            .unwrap_or(&self.font_family)
    }

    pub(in crate::renderer::backends::html_interactive) fn effective_font_language(
        &self,
    ) -> Option<&str> {
        self.font_context.language.as_deref()
    }

    pub(in crate::renderer::backends::html_interactive) fn raster_font_style(
        &self,
    ) -> HtmlFontStyle<'_> {
        HtmlFontStyle {
            family: self.used_font_family(),
            size: self.font_size,
            weight: self.font_weight,
            italic: self.italic,
            #[cfg(target_os = "macos")]
            language: self.effective_font_language(),
        }
    }

    pub(in super::super) fn glyph_metrics(&self, text: &str) -> Option<(f32, f32)> {
        SvgRasterizeOps::html_line_metrics_for_style(text, self.line_metric_style(text))
    }

    pub(in super::super) fn line_metrics(&self, text: &str) -> Option<(f32, f32)> {
        let metrics = self.glyph_metrics(text)?;
        // CSS 2.2 §10.8.1。代替書体だけで描く行でも、親の基準書体の上下幅を確保する。
        if self.normal_line_height
            && !text.is_ascii()
            && let Some((above, below)) =
                SvgRasterizeOps::html_line_metrics_for_style(" ", self.raster_font_style())
        {
            return Some((metrics.0.max(above), metrics.1.max(below)));
        }
        Some(metrics)
    }

    pub(in super::super) fn line_metric_style(&self, text: &str) -> HtmlFontStyle<'_> {
        let mut style = self.raster_font_style();
        // ASCII の行は既知の Arial だけで測れる。代替が必要な行は描画と同じ候補順で測る。
        if !text.is_ascii()
            && let Some(family) = &self.font_context.control_fallback
        {
            style.family = family;
        }
        style
    }

    pub(in super::super) fn line_baseline(&self, text: &str) -> Option<f32> {
        // normal は実際に描画する文字列、指定行高は CSS の基準書体で決まる。
        if self.normal_line_height {
            return self.line_metrics(text).map(|(above, _)| above);
        }
        SvgRasterizeOps::html_text_baseline_for_text(
            text,
            self.used_font_family(),
            self.font_size,
            self.font_weight,
            self.italic,
            self.line_height,
            false,
        )
    }

    pub(super) fn resolve_font_context(&mut self, language: Option<&str>) {
        let Some(language) = language.map(str::trim) else {
            return;
        };
        let lang = (!language.is_empty()).then_some(language);
        if self.effective_font_language() != lang {
            self.font_context.language = lang.map(Arc::from);
            self.localize_font_family();
        }
    }

    pub(in crate::renderer::backends::html_interactive) fn set_font_family(
        &mut self,
        family: String,
    ) {
        self.font_family = family;
        self.font_context.family_specified = true;
        self.localize_font_family();
    }

    pub(in super::super) fn uses_arial(&self) -> bool {
        self.font_family
            .trim_matches(['\'', '"'])
            .eq_ignore_ascii_case("Arial")
    }

    pub(super) fn resolve_control_font(&mut self, tag: Option<&str>) {
        // 部品専用の計測候補を子要素へ継承させない。
        self.font_context.control_fallback =
            if matches!(tag, Some("button" | "input" | "select" | "textarea")) && self.uses_arial()
            {
                self.control_metric_fallback(SvgRasterizeOps::html_control_arial_family())
            } else {
                None
            };
    }

    fn control_metric_fallback(&self, platform_family: &str) -> Option<Arc<str>> {
        // 汎用書体を含む環境では描画用の候補列がすでに言語別に解決されている。
        if platform_family != "Arial" {
            return None;
        }
        self.control_arial_family()
    }

    pub(in super::super) fn localize_control_arial(&mut self) {
        self.font_context.localized_family = self
            .font_context
            .control_fallback
            .clone()
            .or_else(|| self.control_arial_family());
    }

    fn control_arial_family(&self) -> Option<Arc<str>> {
        // Chrome は計算値を Arial のまま保ち、未収録の文字に言語別の代替書体を使う。
        SvgRasterizeOps::resolve_html_font_family(
            Some("Arial, sans-serif"),
            self.effective_font_language(),
        )
        .map(Arc::from)
    }

    pub(super) fn localize_font_family(&mut self) {
        self.font_context.control_fallback = None;
        let language = self.effective_font_language();
        let resolved = if self.font_context.family_specified {
            SvgRasterizeOps::resolve_html_font_family(Some(&self.font_family), language)
        } else {
            SvgRasterizeOps::initial_html_font_family(language)
        };
        self.font_context.localized_family = resolved.map(Arc::from);
    }
}

#[cfg(test)]
#[path = "style_line_strut_tests.rs"]
mod strut_tests;
#[cfg(test)]
#[path = "style_font_context_tests.rs"]
mod tests;
