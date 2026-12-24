use super::{CssStyle, WrappedTextLine, text_baseline_offset};

pub(in super::super) struct WrappedLineLayout<'a> {
    pub(super) lines: &'a [WrappedTextLine],
    pub(super) style: &'a CssStyle,
    pub(in super::super) height: f32,
    baselines: Vec<f32>,
}

impl<'a> WrappedLineLayout<'a> {
    pub(in super::super) fn new(lines: &'a [WrappedTextLine], style: &'a CssStyle) -> Self {
        // 単一行と明示行高は既存の行ボックスを使い、折り返し時だけ各行の書体を調べる。
        let mut height = lines.len() as f32 * style.line_height;
        let mut baselines = Vec::new();
        if lines.len() > 1 && style.normal_line_height && style.text_baseline_offset.is_none() {
            height = 0.0;
            baselines.reserve(lines.len());
            for line in lines {
                let metrics = (!line.text.is_empty())
                    .then(|| style.line_metrics(&line.text))
                    .flatten();
                let (offset, advance) = metrics
                    .map_or((style.font_size, style.line_height), |(above, below)| {
                        (above, (above + below).round())
                    });
                baselines.push(height + offset);
                height += advance;
            }
        }
        Self {
            lines,
            style,
            height,
            baselines,
        }
    }

    pub(super) fn baseline(&self, index: usize) -> f32 {
        self.baselines.get(index).copied().unwrap_or_else(|| {
            text_baseline_offset(&self.lines[index].text, self.style)
                + index as f32 * self.style.line_height
        })
    }
}

#[cfg(all(test, target_os = "macos"))]
mod tests {
    use super::super::WrappedLineBreak;
    use super::{CssStyle, WrappedLineLayout, WrappedTextLine};
    use crate::markdown::svg_rasterize::{HtmlFontFrameCache, SvgRasterizeOps};

    #[test]
    fn latin_only_line_does_not_inherit_japanese_fallback_height() {
        HtmlFontFrameCache::default().with_frame(|| {
            SvgRasterizeOps::with_html_font_render_scope(|| {
                let lines = ["表示", "English", "カード"].map(|text| WrappedTextLine {
                    text: text.into(),
                    break_kind: WrappedLineBreak::SoftWrap,
                });
                let style = CssStyle::from_element(
                    "p",
                    &[
                        ("lang".into(), "ja".into()),
                        (
                            "style".into(),
                            "font-family:system-ui;font-size:16px".into(),
                        ),
                    ],
                    &CssStyle::browser_default(),
                );
                let layout = WrappedLineLayout::new(&lines, &style);
                assert_eq!(layout.height, 24.0 + 18.0 + 24.0);
                assert_eq!(layout.baseline(2) - layout.baseline(0), 42.0);
                let mut explicit = style.clone();
                explicit.normal_line_height = false;
                explicit.line_height = 21.0;
                let specified = WrappedLineLayout::new(&lines, &explicit);
                assert_eq!(specified.height, 63.0);
            })
        });
    }
}
