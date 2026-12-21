use super::{CssStyle, SvgRasterizeOps, ua_control_style};
use crate::markdown::svg_rasterize::HtmlFontFrameCache;

fn control(tag: &str, language: &str, css: &str) -> CssStyle {
    let parent = CssStyle::from_element(
        "form",
        &[("lang".into(), language.into())],
        &CssStyle::browser_default(),
    );
    let style = CssStyle::from_element(tag, &[("style".into(), css.into())], &parent);
    ua_control_style(&style)
}

fn painted(style: &CssStyle, text: &str) -> Vec<(String, String)> {
    let runs = SvgRasterizeOps::html_text_paint_runs(text, style.raster_font_style())
        .expect("the control must have a paint plan");
    assert!(!runs.is_empty());
    runs.into_iter().map(|run| (run.text, run.family)).collect()
}

#[test]
fn japanese_controls_resolve_the_same_fallback_as_localized_sans_serif() {
    HtmlFontFrameCache::default().with_frame(|| {
        for (tag, text) in [
            ("button", "実行"),
            ("input", "架空の名称"),
            ("select", "標準"),
        ] {
            let style = control(tag, "ja-JP", "");
            let mut localized = style.clone();
            localized.set_font_family("Arial, sans-serif".into());
            let mut reference = style.clone();
            reference.set_font_family("Hiragino Kaku Gothic ProN".into());
            assert_eq!(painted(&localized, text), painted(&reference, text));
            assert_eq!(painted(&style, text), painted(&reference, text), "{tag}");
            assert_eq!(style.font_family, "Arial");
            assert_eq!(style.used_font_family(), localized.used_font_family());
            assert_eq!(style.line_metrics(text), reference.line_metrics(text));
        }
    });
}

#[test]
fn controls_preserve_arial_latin_and_the_authors_typeface() {
    HtmlFontFrameCache::default().with_frame(|| {
        let english = control("button", "en", "");
        assert_eq!(english.used_font_family(), "Arial");
        let japanese = control("button", "ja", "");
        assert_eq!(painted(&japanese, "Go"), painted(&english, "Go"));
        let authored = control("input", "ja", "font: 20px 'Arial'");
        assert_eq!(authored.font_size, 20.0);
        assert_eq!(painted(&authored, "保存"), painted(&japanese, "保存"));
        let named = control("select", "ja", "font: 20px Georgia");
        assert_eq!(named.used_font_family(), "Georgia");
        assert_eq!(named.font_size, 20.0);
    });
}
