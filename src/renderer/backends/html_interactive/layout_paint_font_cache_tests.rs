use super::{CssStyle, FontMarkupCache, PaintedText, TextOrigin};

#[test]
fn font_markup_cache_reuses_entries_and_bounds_distinct_lines() {
    let style = CssStyle::browser_default();
    let mut cache = FontMarkupCache::default();
    let first = cache.font_markup_at(
        "Repeated document line",
        &style,
        TextOrigin::Inline(0.0),
        None,
    );
    assert_eq!(
        cache.font_markup_at(
            "Repeated document line",
            &style,
            TextOrigin::Inline(0.0),
            None
        ),
        first
    );
    assert_eq!(cache.entries.len(), 1);
    for index in 0..super::MAX_CACHED_FONT_MARKUPS {
        cache.font_markup_at(
            &format!("Document line {index}"),
            &style,
            TextOrigin::Inline(0.0),
            None,
        );
    }
    assert_eq!(cache.entries.len(), super::MAX_CACHED_FONT_MARKUPS);
    assert!(cache.retained_bytes <= super::MAX_CACHED_FONT_MARKUP_BYTES);
    assert_eq!(
        cache.font_markup_at(
            "Repeated document line",
            &style,
            TextOrigin::Inline(0.0),
            None
        ),
        first
    );
    assert_eq!(cache.entries.len(), super::MAX_CACHED_FONT_MARKUPS);
}

#[test]
fn oversized_markup_is_not_retained_in_the_cache() {
    let mut cache = FontMarkupCache::default();
    let key = super::FontMarkupKey {
        text: "Document line".to_string(),
        font_family: "Example".to_string(),
        language: None,
        font_weight: CssStyle::browser_default().font_weight,
        italic: false,
        x: 0.0_f32.to_bits(),
        upright: false,
        font_size: CssStyle::browser_default().font_size.to_bits(),
        letter_spacing: 0.0_f32.to_bits(),
        features: None,
        adjusted_width: None,
    };
    cache.cache_markup(
        key,
        PaintedText {
            x: 0.0,
            attributes: String::new(),
            content: "x".repeat(super::MAX_CACHED_FONT_MARKUP_BYTES + 1),
        },
    );
    assert_eq!(cache.retained_bytes, 0);
    assert!(cache.entries.is_empty());
}

#[test]
fn cached_payloads_evict_older_entries_before_exceeding_the_byte_budget() {
    let mut cache = FontMarkupCache::default();
    for text in ["First line", "Second line"] {
        cache.cache_markup(
            super::FontMarkupKey {
                text: text.to_string(),
                font_family: "Example".to_string(),
                language: None,
                font_weight: CssStyle::browser_default().font_weight,
                italic: false,
                x: 0.0_f32.to_bits(),
                upright: false,
                font_size: CssStyle::browser_default().font_size.to_bits(),
                letter_spacing: 0.0_f32.to_bits(),
                features: None,
                adjusted_width: None,
            },
            PaintedText {
                x: 0.0,
                attributes: String::new(),
                content: "x".repeat(super::MAX_CACHED_FONT_MARKUP_BYTES / 2 + 1),
            },
        );
    }
    assert_eq!(cache.entries.len(), 1);
    assert!(cache.retained_bytes <= super::MAX_CACHED_FONT_MARKUP_BYTES);
    assert!(cache.entries.keys().all(|key| key.text == "Second line"));
}

#[test]
fn upright_and_inline_runs_keep_separate_paint_origins() {
    let style = CssStyle::browser_default();
    let mut cache = FontMarkupCache::default();
    let inline = TextOrigin::Inline(10.0);
    let upright = TextOrigin::Upright(10.0);
    let first = cache.font_markup_at("漢", &style, inline, None);
    let vertical = cache.font_markup_at("漢", &style, upright, None);
    assert_eq!(cache.entries.len(), 2);
    assert_eq!(first.x, 10.0);
    assert_eq!(cache.font_markup_at("漢", &style, upright, None), vertical);
    assert_eq!(cache.font_markup_at("漢", &style, inline, None), first);
}

#[test]
fn adjusted_width_is_keyed_and_emitted_only_for_mixed_face_runs() {
    let mut style = CssStyle::browser_default();
    style.font_family = "Noto Sans, sans-serif".to_string();
    let mut cache = FontMarkupCache::default();
    let natural = cache.font_markup_at("A日本B", &style, TextOrigin::Inline(0.0), None);
    let narrow = cache.font_markup_at("A日本B", &style, TextOrigin::Inline(0.0), Some(80.0));
    let wide = cache.font_markup_at("A日本B", &style, TextOrigin::Inline(0.0), Some(100.0));

    assert_eq!(cache.entries.len(), 3);
    assert_ne!(natural, narrow);
    assert_ne!(narrow, wide);
    assert!(!natural.content.contains("textLength="));
    for (markup, width) in [(&narrow, 80.0), (&wide, 100.0)] {
        let xml = format!("<text>{}</text>", markup.content);
        let tree = roxmltree::Document::parse(&xml).expect("valid mixed-face SVG");
        let runs = tree.descendants().filter(|n| n.has_tag_name("tspan"));
        let widths: Vec<f32> = runs
            .map(|node| {
                node.attribute("textLength")
                    .expect("run width")
                    .parse()
                    .expect("number")
            })
            .collect();
        assert!(widths.len() >= 2);
        assert!((widths.iter().sum::<f32>() - width).abs() < 0.001);
    }
    assert_eq!(
        cache.font_markup_at("A日本B", &style, TextOrigin::Inline(0.0), Some(80.0)),
        narrow
    );
    assert_eq!(
        cache.font_markup_at("A日本B", &style, TextOrigin::Inline(0.0), Some(100.0)),
        wide
    );
}

#[cfg(target_os = "macos")]
#[test]
fn upright_uses_the_selected_faces_central_baseline() {
    use crate::markdown::svg_rasterize::{HtmlFontFrameCache, SvgRasterizeOps};

    HtmlFontFrameCache::default().with_frame(|| {
        SvgRasterizeOps::with_html_font_render_scope(|| {
            let mut cache = FontMarkupCache::default();
            for (size, expected) in [(14,10.0),(16,10.0),(20,11.0),(24,10.0),(28,11.0)] {
                let style = CssStyle::from_element(
                    "p",
                    &[("lang".into(), "ja".into()), ("style".into(),format!("font-family:system-ui,sans-serif;font-size:{size}px;writing-mode:vertical-rl"))],
                    &CssStyle::browser_default(),
                );
                let inline = cache.font_markup_at("漢", &style, TextOrigin::Inline(10.0), None);
                let upright =
                    cache.font_markup_at("漢", &style, TextOrigin::Upright(10.0), None);
                assert_eq!(inline.x,10.0);
                assert_eq!(upright.x,expected,"{size}px");
                assert_eq!(upright.attributes,inline.attributes);
            }
        });
    });
}
