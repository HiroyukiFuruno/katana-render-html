use super::document::{WrappedLineBreak, WrappedTextLine};
use super::layout::HtmlLayoutRenderer;
use super::layout_paint::paint_text::TextOrigin;
use super::style::{CssStyle, CssTextAlign};
use super::text_metrics::text_width;

#[path = "layout_paint_text_markup.rs"]
mod markup;
#[path = "layout_paint_vertical.rs"]
mod vertical;
#[path = "layout_wrapped_line_layout.rs"]
mod wrapped;
pub(super) use wrapped::WrappedLineLayout;

impl HtmlLayoutRenderer {
    pub(super) fn paint_text_lines(
        &mut self,
        lines: &[String],
        x: f32,
        width: f32,
        baseline_y: f32,
        style: &CssStyle,
    ) {
        for (index, line) in lines.iter().enumerate() {
            /* WHY: 空行は測定やSVG provenanceを作らず、enumerateのindexで行位置は保つ。 */
            if line.is_empty() {
                continue;
            }
            let measured_width = text_width(line, style);
            let offset = text_baseline_offset(line, style);
            self.paint_text_line_with_word_spacing(
                line,
                aligned_text_x_with_width(x, width, style, measured_width),
                baseline_y - style.font_size + offset + index as f32 * style.line_height,
                style,
                measured_width,
                None,
            );
        }
    }

    pub(super) fn paint_wrapped_text_lines(
        &mut self,
        layout: &WrappedLineLayout<'_>,
        x: f32,
        width: f32,
        baseline_y: f32,
    ) {
        let style = layout.style;
        for (index, line) in layout.lines.iter().enumerate() {
            if line.text.is_empty() {
                continue;
            }
            let measured_width = text_width(&line.text, style);
            let extra = justification_spacing(line, &line.text, style, width, measured_width);
            self.paint_text_line_with_word_spacing(
                &line.text,
                aligned_text_x_with_width(x, width, style, measured_width),
                baseline_y - style.font_size + layout.baseline(index),
                style,
                measured_width,
                extra,
            );
        }
    }
}

pub(super) fn justification_spacing(
    line: &WrappedTextLine,
    text: &str,
    style: &CssStyle,
    available: f32,
    measured: f32,
) -> Option<f32> {
    if style.text_align != CssTextAlign::Justify
        || line.break_kind != WrappedLineBreak::SoftWrap
        || available <= measured
    {
        return None;
    }
    let spaces = text.matches(' ').count();
    (spaces > 0).then(|| (available - measured) / spaces as f32)
}

impl HtmlLayoutRenderer {
    pub(super) fn paint_text_line_with_word_spacing(
        &mut self,
        line: &str,
        x: f32,
        baseline_y: f32,
        style: &CssStyle,
        measured_width: f32,
        word_spacing: Option<f32>,
    ) {
        let x = x - self.scroll_x;
        // 行の寸法や入力座標を保ったまま、スクロール後の描画基準線を物理画素に揃える。
        let y = baseline_y - self.scroll_y;
        let scale = self.device_scale_factor;
        let y = if scale > 0.0 {
            (y * scale).round() / scale
        } else {
            y
        };
        let markup = self.text_line_markup(
            line,
            TextOrigin::Inline(x),
            y,
            style,
            measured_width,
            word_spacing,
        );
        let markup = self.generated_html_text_provenance.record(markup);
        self.svg.push_str(&markup);
    }
}

pub(super) fn text_baseline_offset(line: &str, style: &CssStyle) -> f32 {
    style
        .text_baseline_offset
        .unwrap_or_else(|| style.line_baseline(line).unwrap_or(style.font_size))
}

#[cfg(test)]
fn aligned_text_x(line: &str, x: f32, width: f32, style: &CssStyle) -> f32 {
    aligned_text_x_with_width(x, width, style, text_width(line, style))
}

fn aligned_text_x_with_width(x: f32, width: f32, style: &CssStyle, measured_width: f32) -> f32 {
    match style.text_align {
        CssTextAlign::Start => x,
        CssTextAlign::Center => x + (width - measured_width).max(0.0) / 2.0,
        CssTextAlign::End => x + (width - measured_width).max(0.0),
        CssTextAlign::Justify => x,
    }
}

#[cfg(test)]
#[path = "layout_paint_lines_tests.rs"]
mod tests;

#[cfg(test)]
#[path = "layout_paint_lines_empty_tests.rs"]
mod empty_text_tests;
