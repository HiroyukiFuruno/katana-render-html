use super::{
    FINAL_GLYPH_ORIGIN, VIEWPORT_HEIGHT, VIEWPORT_WIDTH, assert_html_frame,
    assert_valid_paint_evidence, open_html_with_audit,
};
use serde_json::{Value, json};
use std::collections::BTreeSet;

#[test]
fn diagnostic_actual_layout_system_ui_font_projection() -> Result<(), String> {
    let mut failures = Vec::new();
    for (language, weight) in [("en", 400_u64), ("en", 700), ("ja", 400), ("ja", 700)] {
        match observe_case(language, weight) {
            Ok(projection) => println!("KRR_SYSTEM_UI_FONT_PROJECTION {projection}"),
            Err(error) => failures.push(format!("{language}/{weight}: {error}")),
        }
    }
    if failures.is_empty() {
        Ok(())
    } else {
        Err(format!("font projection cases failed: {failures:?}"))
    }
}

fn observe_case(language: &str, weight: u64) -> Result<Value, String> {
    let html = format!(
        "<!doctype html><html lang=\"{language}\"><body><p style=\"font-family:system-ui,sans-serif;font-weight:{weight}\">A日本</p></body></html>"
    );
    let (session, audit) =
        open_html_with_audit(&html, FINAL_GLYPH_ORIGIN, VIEWPORT_WIDTH, VIEWPORT_HEIGHT)?;
    assert_html_frame(&session)?;
    assert_valid_paint_evidence(&audit)?;
    let trees = audit["finalGlyphTrees"]
        .as_array()
        .ok_or_else(|| "final glyph tree evidence is absent".to_owned())?;
    let projection = face_projection(trees, weight);
    if projection["selectedFaces"]
        .as_array()
        .is_none_or(Vec::is_empty)
    {
        return Err("selected face projection is empty".to_owned());
    }
    Ok(json!({
        "schema": "krr-system-ui-font-projection-v1",
        "language": language,
        "weight": weight,
        "text": "A日本",
        "selectedFaces": projection["selectedFaces"],
        "sfnsRequestedWeightMatch": projection["sfnsRequestedWeightMatch"],
        "sfnsWghtAxisMatch": projection["sfnsWghtAxisMatch"],
        "sfnsFaceCount": projection["sfnsFaceCount"],
    }))
}

fn face_projection(trees: &[Value], weight: u64) -> Value {
    let mut names = BTreeSet::new();
    let mut sfns_faces = BTreeSet::new();
    let mut requested_match = false;
    let mut axis_match = false;
    for tree in trees {
        let Some(faces) = tree["faces"].as_array() else {
            continue;
        };
        let Some(spans) = tree["textSpans"].as_array() else {
            continue;
        };
        for face in faces {
            if face["glyphCount"].as_u64().unwrap_or(0) == 0 {
                continue;
            }
            let Some(name) = face["source"]["post_script_name"].as_str() else {
                continue;
            };
            names.insert(name.to_owned());
            let face_id = &face["faceId"];
            if !name.starts_with(".SFNS") {
                continue;
            }
            sfns_faces.insert(name.to_owned());
            for span in spans {
                if span["glyphCount"].as_u64().unwrap_or(0) == 0
                    || span["requested"]["weight"].as_u64() != Some(weight)
                    || !span["faces"]
                        .as_array()
                        .is_some_and(|rows| rows.iter().any(|row| row["faceId"] == *face_id))
                {
                    continue;
                }
                requested_match = true;
                axis_match |= span["layoutVariations"].as_array().is_some_and(|rows| {
                    rows.iter().any(|row| {
                        row["tag"] == "wght" && row["value"].as_f64() == Some(weight as f64)
                    })
                });
            }
        }
    }
    json!({"selectedFaces": names, "sfnsFaceCount": sfns_faces.len(),
           "sfnsRequestedWeightMatch": requested_match, "sfnsWghtAxisMatch": axis_match})
}
