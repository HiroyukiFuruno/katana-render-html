use super::{CssLength, CssStyle};

#[test]
fn normal_line_height_uses_font_metrics_and_preserves_explicit_values() {
    use crate::renderer::backends::html_document::HtmlDocumentNode;
    let children = vec![HtmlDocumentNode::Text("日本語".to_string())];
    let mut style = CssStyle::browser_default();
    style.font_family = "Hiragino Sans, sans-serif".to_string();
    style.resolve_text_line_height(&children);
    assert!(style.line_height >= style.font_size);
    style.apply_line_height("1.65");
    style.resolve_text_line_height(&children);
    assert_eq!(style.line_height, 26.390625);
    style.apply_line_height("normal");
    assert!(style.normal_line_height);
}

#[test]
fn percentage_width_and_max_width_resolve_against_available_space() {
    let attributes = vec![(
        "style".to_string(),
        "width: 75%; max-width: 200px".to_string(),
    )];
    let style = CssStyle::from_attributes(&attributes, &CssStyle::browser_default());

    assert_eq!(style.explicit_width(400.0), Some(200.0));
    assert_eq!(style.explicit_width(200.0), Some(150.0));

    let max_only = vec![("style".to_string(), "max-width: 120px".to_string())];
    let max_only = CssStyle::from_attributes(&max_only, &CssStyle::browser_default());
    assert_eq!(max_only.box_width(400.0), 120.0);
}

#[test]
fn assigned_flow_width_replaces_pre_layout_width_constraints() {
    let mut assigned_outer = CssStyle::from_attributes(
        &[(
            "style".to_string(),
            "box-sizing: content-box; min-width: 60px; max-width: 80px; padding: 10px".to_string(),
        )],
        &CssStyle::browser_default(),
    );
    assigned_outer.assign_outer_width(120.0);
    assert_eq!(assigned_outer.box_width(200.0), 120.0);
    assert_eq!(assigned_outer.width, Some(CssLength::Px(100.0)));
    assert_eq!(assigned_outer.min_width, None);
    assert_eq!(assigned_outer.max_width, None);
}

#[test]
fn relative_font_and_box_lengths_resolve_without_unitless_line_height_bug() {
    let attributes = vec![(
        "style".to_string(),
        "font-size: 1.5rem; line-height: 1.25; padding: 0.5em; margin-top: -1rem".to_string(),
    )];
    let style = CssStyle::from_attributes(&attributes, &CssStyle::browser_default());

    assert_eq!(style.font_size, 24.0);
    assert_eq!(style.line_height, 30.0);
    assert_eq!(style.padding_top, 12.0);
    assert_eq!(style.margin_top, -16.0);
}

#[test]
fn heading_em_font_size_uses_parent_size_instead_of_user_agent_heading_size() {
    let mut parent = CssStyle::browser_default();
    parent.font_size = 14.0;
    let style = CssStyle::from_element(
        "h1",
        &[("style".to_string(), "font-size: 1.45em".to_string())],
        &parent,
    );
    assert!((style.font_size - 20.3).abs() < 0.01, "{}", style.font_size);
}

#[test]
fn heading_defaults_use_chromium_em_metrics_and_author_overrides() {
    let mut inherited = CssStyle::browser_default();
    inherited.font_size = 20.0;
    let expected = [
        ("h1", 40.0, 26.8),
        ("h2", 30.0, 24.9),
        ("h3", 23.4, 23.4),
        ("h4", 20.0, 26.6),
        ("h5", 16.6, 27.722),
        ("h6", 13.4, 31.222),
    ];
    for (tag, font_size, margin) in expected {
        let style = CssStyle::from_element(tag, &[], &inherited);
        assert!((style.font_size - font_size).abs() < 0.001, "{tag}");
        assert!((style.margin_top - margin).abs() < 0.001, "{tag}");
    }
    let authored = CssStyle::from_element(
        "h1",
        &[("style".to_string(), "font-size:24px;margin:0".to_string())],
        &inherited,
    );
    assert_eq!(authored.font_size, 24.0);
    assert_eq!((authored.margin_top, authored.margin_bottom), (0.0, 0.0));
}

#[test]
fn unitless_line_height_resolves_after_font_size_and_scales_when_inherited() {
    let before_font_size = vec![(
        "style".to_string(),
        "line-height: 1.5; font-size: 20px".to_string(),
    )];
    let parent = CssStyle::from_attributes(&before_font_size, &CssStyle::browser_default());
    assert_eq!(parent.line_height, 30.0);

    let child_attributes = vec![("style".to_string(), "font-size: 24px".to_string())];
    let child = CssStyle::from_attributes(&child_attributes, &parent);
    assert_eq!(child.line_height, 36.0);

    let fixed_parent = vec![(
        "style".to_string(),
        "line-height: 30px; font-size: 20px".to_string(),
    )];
    let fixed_parent = CssStyle::from_attributes(&fixed_parent, &CssStyle::browser_default());
    let fixed_child = CssStyle::from_attributes(&child_attributes, &fixed_parent);
    assert_eq!(fixed_child.line_height, 30.0);
}

#[test]
fn invalid_line_height_does_not_erase_the_inherited_value() {
    let attributes = vec![("style".to_string(), "line-height: invalid".to_string())];
    let inherited = CssStyle::browser_default();
    let style = CssStyle::from_attributes(&attributes, &inherited);

    assert_eq!(style.line_height, inherited.line_height);
    assert_eq!(style.line_height_factor, inherited.line_height_factor);
}

#[test]
fn monospace_families_use_their_advance_width_for_layout_measurement() {
    let proportional = CssStyle::browser_default();
    let monospace = CssStyle::from_attributes(
        &[(
            "style".to_string(),
            "font-family: IBM Plex Mono, monospace".to_string(),
        )],
        &proportional,
    );

    assert_eq!(proportional.text_character_width_factor(), 0.55);
    assert_eq!(monospace.text_character_width_factor(), 0.6);
}

#[test]
fn hidden_attribute_maps_to_display_none() {
    let attributes = vec![("hidden".to_string(), String::new())];
    let style = CssStyle::from_attributes(&attributes, &CssStyle::browser_default());

    assert_eq!(style.display, taffy::style::Display::None);
}
