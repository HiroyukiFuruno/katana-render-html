use super::super::style::{CssOverflowAxis, CssStyle, CssWritingMode};
use super::{InlineFlowState, InlineMeasurement};
use icu_segmenter::GraphemeClusterSegmenter;
use unicode_bidi::{BidiInfo, Level};

pub(super) fn painted_line(
    text: &str,
    measured: f32,
    available: f32,
    style: &CssStyle,
    inline: &InlineFlowState,
) -> Option<(String, f32)> {
    if measured <= available {
        return None;
    }
    // 省略の指定は行を収容するブロックのものを使う。
    let block = inline.root_style()?;
    if !block.text_overflow_ellipsis
        || block.computed_overflow_axes().0 == CssOverflowAxis::Visible
        || block.text_flow.writing_mode != CssWritingMode::HorizontalTb
        || !inline.has_single_text_run()
        || BidiInfo::new(text, Some(Level::ltr())).has_rtl()
    {
        return None;
    }
    shorten(text, available, |candidate| {
        InlineMeasurement::text_width(candidate, style)
    })
}

fn shorten(text: &str, available: f32, measure: impl Fn(&str) -> f32) -> Option<(String, f32)> {
    let ends: Vec<_> = GraphemeClusterSegmenter::new()
        .segment_str(text)
        .skip(1)
        .take_while(|end| *end < text.len())
        .collect();
    // 先頭の書記素が収まらない場合も、その文字自体をクリップする。
    let first = *ends.first()?;
    if measure(&text[..first]) >= available {
        return None;
    }
    let mut candidate = String::new();
    let mut measure_prefix = |end: usize| {
        candidate.clear();
        candidate.push_str(&text[..end]);
        candidate.push('…');
        measure(&candidate)
    };
    let count = ends.partition_point(|&end| measure_prefix(end) <= available);
    let end = ends[count.saturating_sub(1)];
    let width = measure_prefix(end);
    Some((candidate, width))
}

#[cfg(test)]
mod tests {
    use super::shorten;
    use icu_segmenter::GraphemeClusterSegmenter;

    fn width(text: &str) -> f32 {
        GraphemeClusterSegmenter::new()
            .segment_str(text)
            .skip(1)
            .count() as f32
    }

    #[test]
    fn truncation_keeps_graphemes_and_the_first_character_intact() {
        assert_eq!(shorten("漢字", 0.5, width), None);
        assert_eq!(shorten("漢", 0.5, width), None);
        assert_eq!(shorten("漢字", 1.5, width), Some(("漢…".into(), 2.0)));
        assert_eq!(
            shorten("か\u{3099}👩‍💻日本語", 3.0, width),
            Some(("か\u{3099}👩‍💻…".into(), 3.0))
        );
    }
}
