use super::{CssStyle, FontMarkupCache, HtmlPaintFontRun, PaintedText, TextOrigin};

#[test]
fn single_face_uses_resolved_family_and_escapes_text() {
    let mut style = CssStyle::browser_default();
    style.font_family = "Noto Sans, sans-serif".to_string();
    let mut cache = FontMarkupCache::default();
    let PaintedText {
        attributes: family,
        content,
        ..
    } = cache.font_markup_at("Summary & <text>", &style, TextOrigin::Inline(0.0), None);
    assert_eq!(family, "font-family=\"&quot;Noto Sans&quot;\"");
    assert_eq!(content, "Summary &amp; &lt;text&gt;");
}

#[test]
fn mixed_latin_and_japanese_emits_per_face_tspans() {
    let mut style = CssStyle::browser_default();
    style.font_family = "Noto Sans, sans-serif".to_string();
    let mut cache = FontMarkupCache::default();
    let PaintedText {
        attributes: family,
        content,
        ..
    } = cache.font_markup_at("A日本B", &style, TextOrigin::Inline(0.0), None);
    assert!(family.contains("font-family="));
    assert!(content.contains("<tspan x=\"0\" font-family="));
    assert!(content.contains("A"));
    assert!(content.contains("日本"));
    assert!(content.contains("B"));
}

#[test]
fn positioned_font_runs_follow_the_origin_and_typography_changes() {
    let mut style = CssStyle::browser_default();
    style.font_family = "Noto Sans, sans-serif".to_string();
    let mut cache = FontMarkupCache::default();
    let first = cache.font_markup_at("A日本B", &style, TextOrigin::Inline(10.0), None);
    assert!(first.content.contains("<tspan x=\"10\""));
    let shifted = cache.font_markup_at("A日本B", &style, TextOrigin::Inline(20.0), None);
    assert!(shifted.content.contains("<tspan x=\"20\""));
    assert_ne!(first, shifted);
    style.font_size *= 2.0;
    let enlarged = cache.font_markup_at("A日本B", &style, TextOrigin::Inline(10.0), None);
    assert_ne!(first, enlarged);
    style.letter_spacing = 1.0;
    assert_ne!(
        enlarged,
        cache.font_markup_at("A日本B", &style, TextOrigin::Inline(10.0), None)
    );
}

#[test]
fn positioned_font_runs_do_not_apply_external_following_trim_to_prefix() {
    let mut style = CssStyle::browser_default();
    style.font_family = "Noto Sans, sans-serif".to_string();
    style.letter_spacing = 1.25;
    style.inline_following_text = Some('）');
    let prefix = "）";
    let runs = vec![
        HtmlPaintFontRun::plain("Prefix Face".to_string(), prefix.to_string()),
        HtmlPaintFontRun::plain("Next Face".to_string(), "A".to_string()),
    ];

    let (_, content) = super::multi_run_markup(&style, runs, 10.0, None);
    let expected_x = 10.0
        + super::super::super::text_metrics::text_width_at_inline_end(prefix, &style, false)
        + style.letter_spacing;
    assert!(
        content.contains(&format!("<tspan x=\"{expected_x}\"")),
        "prefix position must exclude external following trim and retain letter spacing: {content}"
    );
}

#[test]
fn empty_font_runs_preserve_author_family_and_xml_escaping() {
    let mut style = CssStyle::browser_default();
    style.font_family = "Example & <Family>".to_string();
    let (family, content) = super::single_run_markup("A & <B>", &style, None);
    assert_eq!(family, "font-family=\"Example &amp; &lt;Family&gt;\"");
    assert_eq!(content, "A &amp; &lt;B&gt;");
    assert_eq!(
        super::font_runs_markup("A & <B>", &style, None, 0.0, None),
        (family.clone(), content.clone())
    );
    assert_eq!(
        super::font_runs_markup("A & <B>", &style, Some(Vec::new()), 0.0, None),
        (family, content)
    );
    style.font_family = "system-ui, sans-serif".to_string();
    assert_eq!(
        super::font_runs_markup("text", &style, None, 0.0, None).0,
        "font-family=\"system-ui, sans-serif\""
    );
}

#[test]
fn resolved_families_are_css_serialized_before_xml_escaping() -> Result<(), std::fmt::Error> {
    let style = CssStyle::browser_default();
    for family in [".Hidden Font", "Face \"quoted\" \\ path & <tag>"] {
        let expected_attribute = serialized_family_attribute(family)?;
        let single = super::font_runs_markup(
            "x",
            &style,
            Some(vec![HtmlPaintFontRun::plain(
                family.to_string(),
                "x".to_string(),
            )]),
            0.0,
            None,
        );
        assert_eq!(single.0, expected_attribute);

        let multi = super::font_runs_markup(
            "xy",
            &style,
            Some(vec![
                HtmlPaintFontRun::plain(family.to_string(), "x".to_string()),
                HtmlPaintFontRun::plain("Other Face".to_string(), "y".to_string()),
            ]),
            0.0,
            None,
        );
        assert!(multi.1.contains(&expected_attribute));
    }
    Ok(())
}

#[test]
fn variable_font_markup_serializes_settings_escapes_xml_and_skips_invalid_tags() {
    let run = HtmlPaintFontRun {
        family: "Face & <tag>".to_string(),
        text: "x".to_string(),
        variations: vec![
            resvg::usvg::FontVariation::new(*b"wght", 650.0),
            resvg::usvg::FontVariation::new(*b"wdth", 80.0),
            resvg::usvg::FontVariation::new([0xff, 0xfe, 0xfd, 0xfc], 1.0),
        ],
    };

    let markup = super::resolved_run_markup(&run);

    assert_eq!(
        markup,
        "font-family=\"&quot;Face &amp; &lt;tag&gt;&quot;\" font-optical-sizing=\"none\" \
         font-variation-settings=\"&quot;wght&quot; 650, &quot;wdth&quot; 80\""
    );
}

fn serialized_family_attribute(family: &str) -> Result<String, std::fmt::Error> {
    let mut serialized = String::new();
    cssparser::serialize_string(family, &mut serialized)?;
    Ok(format!(
        "font-family=\"{}\"",
        super::super::super::svg::escape_xml(&serialized)
    ))
}
