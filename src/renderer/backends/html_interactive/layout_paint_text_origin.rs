use super::{CssStyle, HtmlPaintFontRun, SvgRasterizeOps};

#[derive(Clone, Copy)]
pub(in super::super::super) enum TextOrigin {
    Inline(f32),
    Upright(f32),
}

impl TextOrigin {
    pub(super) fn x(self) -> f32 {
        match self {
            Self::Inline(x) | Self::Upright(x) => x,
        }
    }

    pub(super) fn paint_x(self, style: &CssStyle, runs: Option<&[HtmlPaintFontRun]>) -> f32 {
        match (self, runs) {
            (Self::Upright(x), Some([run])) => x + fallback_shift(style, run).unwrap_or_default(),
            _ => self.x(),
        }
    }
}

fn fallback_shift(style: &CssStyle, run: &HtmlPaintFontRun) -> Option<f32> {
    let primary = style.used_font_family();
    if primary == run.family {
        return Some(0.0);
    }
    // 行高を0にして行の中央から欧文基準線までの距離を得る。
    // 列と入力範囲は動かさず、正立字形だけ描画書体の中央基準線に揃える。
    let offset = |family: &str| {
        SvgRasterizeOps::html_text_baseline_for_text(
            &run.text,
            family,
            style.font_size,
            style.font_weight,
            style.italic,
            0.0,
            false,
        )
    };
    Some(offset(&run.family)? - offset(primary)?)
}

#[cfg(test)]
mod tests {
    use super::{CssStyle, HtmlPaintFontRun, TextOrigin};

    #[test]
    fn unresolved_or_mixed_faces_keep_the_column_origin() {
        let style = CssStyle::browser_default();
        let runs = [
            HtmlPaintFontRun::plain("Noto Sans".into(), "A".into()),
            HtmlPaintFontRun::plain("Noto Sans CJK JP".into(), "漢".into()),
        ];
        let origin = TextOrigin::Upright(17.5);
        for faces in [None, Some(&runs[..0]), Some(&runs[..])] {
            assert_eq!(origin.paint_x(&style, faces), 17.5);
        }
    }

    #[test]
    fn single_primary_face_keeps_the_same_origin_in_both_orientations() {
        let style = CssStyle::browser_default();
        let runs = [HtmlPaintFontRun::plain(
            style.used_font_family().into(),
            "A".into(),
        )];
        for origin in [TextOrigin::Inline(17.5), TextOrigin::Upright(17.5)] {
            assert_eq!(origin.paint_x(&style, Some(&runs)), 17.5);
        }
    }
}
