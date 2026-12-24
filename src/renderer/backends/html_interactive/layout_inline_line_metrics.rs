use super::super::style::CssStyle;

#[derive(Clone, Copy, Default)]
pub(super) struct InlineLineMetrics {
    baseline: Option<f32>,
    descent: f32,
}

impl InlineLineMetrics {
    pub(super) fn add_box(&mut self, baseline: f32, height: f32) {
        self.baseline = Some(
            self.baseline
                .map_or(baseline, |current| current.max(baseline)),
        );
        self.descent = self.descent.max(height - baseline);
    }
    pub(super) fn baseline(&self) -> Option<f32> {
        self.baseline
    }

    pub(super) fn height(&self) -> Option<f32> {
        self.baseline.map(|ascent| ascent + self.descent)
    }

    pub(super) fn add_strut(&mut self, style: &CssStyle) {
        self.add_text("strut", style);
    }

    // 折り返しのない行では親が解決した行高を保つ。改行・空白でも同じ基準を使う。
    pub(super) fn add_unwrapped_text(&mut self, text: &str, style: &CssStyle) {
        if !text
            .chars()
            .all(super::super::layout_text::is_css_whitespace)
            && let Some(baseline) = style.line_baseline(text)
        {
            self.add_box(baseline, style.line_height);
        }
    }

    pub(super) fn add_text(&mut self, text: &str, style: &CssStyle) {
        if text
            .chars()
            .all(super::super::layout_text::is_css_whitespace)
        {
            return;
        }
        // 日本語から欧文へ折り返した行に、前の行のフォールバック書体の高さを持ち越さない。
        if style.normal_line_height {
            if let Some((above, below)) = style.line_metrics(text) {
                self.add_box(above, (above + below).round());
            }
        } else if let Some(baseline) = style.line_baseline(text) {
            self.add_box(baseline, style.line_height);
        }
    }
}

#[cfg(test)]
mod tests {
    use super::{CssStyle, InlineLineMetrics};

    #[test]
    fn zero_sized_text_does_not_contribute_line_extents() {
        let mut style = CssStyle::browser_default();
        style.font_size = 0.0;
        style.line_height = 0.0;
        let mut metrics = InlineLineMetrics::default();
        metrics.add_text("visible source with zero font size", &style);
        assert_eq!(metrics.baseline(), None);
        assert_eq!(metrics.height(), None);
        metrics.add_text("visible text", &CssStyle::browser_default());
        assert!(metrics.height().is_some_and(|height| height > 0.0));
    }

    #[cfg(target_os = "macos")]
    #[test]
    fn latin_line_uses_its_own_descent_after_wrapping_mixed_content() {
        use crate::markdown::svg_rasterize::{HtmlFontFrameCache, SvgRasterizeOps};
        HtmlFontFrameCache::default().with_frame(|| {
            SvgRasterizeOps::with_html_font_render_scope(|| {
                let mut style = CssStyle::from_element(
                    "p",
                    &[
                        ("lang".into(), "ja".into()),
                        ("style".into(), "font-family:system-ui".into()),
                    ],
                    &CssStyle::browser_default(),
                );
                style.line_height = 24.0;
                let mut line = InlineLineMetrics::default();
                line.add_text("unbreakabletoken", &style);
                assert_eq!(line.height(), Some(18.0));
                line.add_text("日本語", &style);
                assert_eq!(line.height(), Some(24.0));
            })
        });
    }

    #[test]
    fn normal_strut_uses_parent_font_metrics_when_child_text_is_smaller() {
        let parent = CssStyle {
            font_size: 24.0,
            normal_line_height: true,
            ..CssStyle::browser_default()
        };
        let mut metrics = InlineLineMetrics::default();
        metrics.add_strut(&parent);
        let parent_height = metrics.height();
        assert!(parent_height.is_some_and(|height| height >= parent.font_size));

        let child = CssStyle {
            font_size: 8.0,
            line_height: 10.0,
            normal_line_height: false,
            ..CssStyle::browser_default()
        };
        metrics.add_text("small", &child);
        assert_eq!(metrics.height(), parent_height);
    }
}
