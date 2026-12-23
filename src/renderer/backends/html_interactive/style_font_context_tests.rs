use super::CssStyle;

#[test]
fn control_metrics_use_the_localized_list_only_for_non_ascii_with_plain_arial() {
    let mut style = CssStyle::browser_default();
    style.resolve_font_context(Some("ja-JP"));
    style.set_font_family("Arial".into());
    assert!(style.control_metric_fallback("Arial, sans-serif").is_none());
    let fallback = style.control_metric_fallback("Arial");
    assert_eq!(fallback, style.control_arial_family());
    // 計測側の分岐は、端末のフォントの有無に左右されない候補列でも検証する。
    style.font_context.control_fallback = Some("Arial, sans-serif".into());
    assert_eq!(style.line_metric_style("Go").family, "Arial");
    assert_eq!(style.line_metric_style("実行").family, "Arial, sans-serif");
    assert_eq!(
        style.line_metric_style("Go実行").family,
        "Arial, sans-serif"
    );
    style.resolve_control_font(Some("span"));
    assert_eq!(style.line_metric_style("実行").family, "Arial");
}

#[test]
fn font_family_recomputes_the_inherited_localized_fallback() {
    let mut inherited = CssStyle::from_element(
        "div",
        &[("lang".into(), "ja".into())],
        &CssStyle::browser_default(),
    );
    inherited.set_font_family(" -apple-system, Georgia, Sans-Serif ".into());
    let mut authored = CssStyle::from_element(
        "span",
        &[(
            "style".into(),
            "font-family: blinkmacsystemfont, monospace, sans-serif".into(),
        )],
        &inherited,
    );
    for style in [&inherited, &authored] {
        let resolved =
            super::SvgRasterizeOps::resolve_html_font_family(Some(&style.font_family), Some("ja"));
        assert_eq!(
            style.used_font_family(),
            resolved.as_deref().unwrap_or(&style.font_family)
        );
    }
    #[cfg(target_os = "linux")]
    assert_eq!(
        authored.used_font_family(),
        "monospace, Noto Sans JP, Noto Sans CJK JP, sans-serif"
    );
    authored.set_font_family("Arial".into());
    assert_eq!(authored.used_font_family(), "Arial");
}

#[test]
fn effective_language_inherits_trims_and_clears_on_an_empty_override() {
    let root = CssStyle::from_element(
        "html",
        &[("lang".into(), " ja-JP ".into())],
        &CssStyle::browser_default(),
    );
    let inherited = CssStyle::from_element("p", &[], &root);
    let overridden =
        CssStyle::from_element("span", &[("lang".into(), "zh-Hans".into())], &inherited);
    let empty = CssStyle::from_element("em", &[("lang".into(), "  ".into())], &overridden);

    assert_eq!(root.effective_font_language(), Some("ja-JP"));
    assert_eq!(inherited.effective_font_language(), Some("ja-JP"));
    assert_eq!(overridden.effective_font_language(), Some("zh-Hans"));
    assert_eq!(empty.effective_font_language(), None);
}

#[test]
fn changing_language_relocalizes_an_existing_authored_family() {
    let mut style = CssStyle::browser_default();
    style.set_font_family("sans-serif".into());

    style.resolve_font_context(Some("ja-JP"));

    assert_eq!(style.effective_font_language(), Some("ja-JP"));
    let family = style.used_font_family().to_owned();
    assert!(!family.is_empty());
    style.resolve_font_context(Some(" ja-JP "));
    assert_eq!(style.effective_font_language(), Some("ja-JP"));
    assert_eq!(style.used_font_family(), family);
}

#[cfg(target_os = "linux")]
#[test]
fn linux_font_locale_localizes_inherited_generics_and_preserves_explicit_families() {
    let root = CssStyle::from_element(
        "html",
        &[
            ("lang".into(), "ja-JP".into()),
            (
                "style".into(),
                "font-family: -apple-system, Georgia, sans-serif".into(),
            ),
        ],
        &CssStyle::browser_default(),
    );
    let paragraph = CssStyle::from_element("p", &[], &root);
    assert_eq!(
        paragraph.used_font_family(),
        "Georgia, Noto Sans JP, Noto Sans CJK JP, sans-serif"
    );
    let inherited = CssStyle::from_element("span", &[("lang".into(), "en".into())], &paragraph);
    assert_eq!(
        inherited.used_font_family(),
        "-apple-system, Georgia, sans-serif"
    );
    let authored = CssStyle::from_element(
        "span",
        &[("style".into(), "font-family: Arial".into())],
        &root,
    );
    assert_eq!(authored.used_font_family(), "Arial");
}

#[cfg(target_os = "macos")]
#[test]
fn default_generic_and_named_fonts_survive_language_changes() {
    let ja = CssStyle::from_element(
        "html",
        &[("lang".into(), "ja-JP".into())],
        &CssStyle::browser_default(),
    );
    let element = |css: &str| CssStyle::from_element("p", &[("style".into(), css.into())], &ja);
    let bold = element("font-weight: bold");
    assert_eq!(
        super::SvgRasterizeOps::resolve_html_font_family(None, Some("ja-JP")).as_deref(),
        Some("Hiragino Kaku Gothic ProN, sans-serif")
    );
    assert_eq!(
        Some(bold.used_font_family()),
        super::SvgRasterizeOps::initial_html_font_family(Some("ja-JP")).as_deref()
    );
    let explicit = element("font-family: Hiragino Kaku Gothic ProN;font-weight:bold");
    assert_eq!(explicit.used_font_family(), "Hiragino Kaku Gothic ProN");
    let list = "Hiragino Kaku Gothic ProN, sans-serif";
    let mixed = element(&format!("font-family: {list};font-weight:bold"));
    assert_eq!(
        Some(mixed.used_font_family()),
        super::SvgRasterizeOps::resolve_html_font_family(Some(list), Some("ja-JP")).as_deref()
    );
    assert_ne!(bold.used_font_family(), explicit.used_font_family());
    for text in ["Start", "保存abc"] {
        let metrics = explicit
            .line_metrics(text)
            .expect("explicit Japanese text metrics");
        assert_eq!(mixed.line_metrics(text), Some(metrics));
        assert_eq!(bold.line_metrics(text), Some(metrics));
    }
    for serif in [element("font-family: serif"), element("font: 16px serif")] {
        assert_eq!(serif.used_font_family(), "Hiragino Mincho ProN, serif");
        let english = CssStyle::from_element("em", &[("lang".into(), "en".into())], &serif);
        assert_eq!(english.used_font_family(), "serif");
        let back = CssStyle::from_element("span", &[("lang".into(), "ja".into())], &english);
        assert_eq!(back.used_font_family(), serif.used_font_family());
    }
    let code = CssStyle::from_element("code", &[], &ja);
    assert_eq!(code.used_font_family(), "Osaka-Mono, monospace");
    assert_eq!(element("font-family: Times").used_font_family(), "Times");
}

#[test]
fn document_root_localizes_once_and_preserves_explicit_child_fonts() {
    let root = CssStyle::document_root(620.0, 900.0);
    let expected = super::SvgRasterizeOps::initial_html_font_family(None);
    assert_eq!(
        root.used_font_family(),
        expected.as_deref().unwrap_or("serif")
    );
    let child = CssStyle::from_element("p", &[], &root);
    assert_eq!(child.used_font_family(), root.used_font_family());
    let explicit =
        CssStyle::from_element("b", &[("style".into(), "font-family:Arial".into())], &child);
    assert_eq!(explicit.used_font_family(), "Arial");
}
