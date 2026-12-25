use super::{
    BOLD_WEIGHT, FINAL_GLYPH_ORIGIN, NORMAL_WEIGHT, VIEWPORT_HEIGHT, VIEWPORT_WIDTH,
    assert_html_frame, assert_valid_paint_evidence, open_html_with_audit,
};

#[path = "svg_rasterize_html_font_arial_locale_tests.rs"]
mod arial_locale_tests;

#[path = "svg_rasterize_html_font_final_span_match.rs"]
mod span;
use span::final_span_uses_face_prefix;
#[path = "svg_rasterize_html_font_coretext_oracle_tests.rs"]
mod coretext_oracle;
#[path = "svg_rasterize_html_font_weight_projection_tests.rs"]
mod weight_projection;
#[path = "svg_rasterize_html_font_zh_hans_tests.rs"]
mod zh_hans_tests;

#[test]
fn actual_layout_regular_system_ui_matches_coretext_and_sfns_wght() -> Result<(), String> {
    assert_actual_layout_weight_faces("en", NORMAL_WEIGHT)?;
    assert_actual_layout_weight_faces("ja", NORMAL_WEIGHT)
}

#[test]
fn actual_layout_bold_system_ui_matches_coretext_and_sfns_wght() -> Result<(), String> {
    assert_actual_layout_weight_faces("en", BOLD_WEIGHT)?;
    assert_actual_layout_weight_faces("ja", BOLD_WEIGHT)
}

fn assert_actual_layout_weight_faces(language: &str, weight: u64) -> Result<(), String> {
    let html = weighted_system_ui_html(language, weight);
    let (session, audit) =
        open_html_with_audit(&html, FINAL_GLYPH_ORIGIN, VIEWPORT_WIDTH, VIEWPORT_HEIGHT)?;
    assert_html_frame(&session)?;
    assert_valid_paint_evidence(&audit)?;
    assert_weight_and_final_faces(&audit, language, weight)
}

fn weighted_system_ui_html(language: &str, weight: u64) -> String {
    format!(
        "<!doctype html><html lang=\"{language}\"><body><p style=\"font-family:system-ui,sans-serif;font-weight:{weight}\">A日本</p></body></html>"
    )
}

fn assert_weight_and_final_faces(
    audit: &serde_json::Value,
    language: &str,
    weight: u64,
) -> Result<(), String> {
    assert_computed_weight(audit, weight)?;
    let trees = audit["finalGlyphTrees"]
        .as_array()
        .ok_or_else(|| "final glyph tree evidence is absent".to_owned())?;
    assert_eq!(audit["finalGlyphDropped"], 0);
    assert_eq!(audit["finalGlyphErrors"], serde_json::json!([]));
    assert!(trees.iter().all(|tree| {
        tree["glyphLayoutDropped"] == 0 && tree["glyphLayoutErrors"] == serde_json::json!([])
    }));
    coretext_oracle::assert_cjk_face_matches_coretext(trees, language, weight)?;
    assert!(final_span_uses_face_prefix(trees, weight, ".SFNS"));
    Ok(())
}

fn assert_computed_weight(audit: &serde_json::Value, weight: u64) -> Result<(), String> {
    let markup = audit["htmlFontMarkups"]
        .as_array()
        .and_then(|markups| {
            markups.iter().find(|row| {
                row["computedWeight"] == weight && row["resolvedRunStatus"] == "resolved"
            })
        })
        .ok_or_else(|| format!("layout did not resolve font weight {weight}"))?;
    assert_eq!(markup["effectiveSvgWeight"], weight);
    Ok(())
}
