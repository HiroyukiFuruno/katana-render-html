use serde_json::json;

pub(super) fn layout_runs_for_face(
    tree: &serde_json::Value,
    face_id: &str,
) -> Option<Vec<serde_json::Value>> {
    let mut runs = Vec::new();
    let Some(spans) = tree.get("textSpans").and_then(serde_json::Value::as_array) else {
        return Some(runs);
    };
    for span in spans {
        if let Some(run) = layout_run_for_face(tree, span, face_id)? {
            runs.push(run);
        }
    }
    Some(runs)
}

fn layout_run_for_face(
    tree: &serde_json::Value,
    span: &serde_json::Value,
    face_id: &str,
) -> Option<Option<serde_json::Value>> {
    let span_face = span_face(span, face_id);
    let Some(span_face) = span_face else {
        return Some(None);
    };
    let glyph_count = span_face.get("glyphCount")?.as_u64()?;
    if glyph_count == 0 {
        return None;
    }
    Some(Some(layout_run_value(
        tree,
        span,
        span_face,
        face_id,
        glyph_count,
    )?))
}

fn span_face<'a>(span: &'a serde_json::Value, face_id: &str) -> Option<&'a serde_json::Value> {
    span.get("faces")?
        .as_array()?
        .iter()
        .find(|face| face.get("faceId").and_then(serde_json::Value::as_str) == Some(face_id))
}

fn layout_run_value(
    tree: &serde_json::Value,
    span: &serde_json::Value,
    span_face: &serde_json::Value,
    face_id: &str,
    glyph_count: u64,
) -> Option<serde_json::Value> {
    Some(json!({
        "paintCall": tree.get("paintCall").and_then(serde_json::Value::as_u64)?,
        "treePath": tree.get("treePath").and_then(serde_json::Value::as_str)?,
        "faceId": face_id, "glyphCount": glyph_count,
        "layoutVariations": span.get("layoutVariations")?.as_array()?.clone(),
        "derivedEffectiveVariations": span_face.get("effectiveVariations")?.as_array()?.clone(),
        "derivedAppliedDesignCoordinates": span_face
            .get("derivedAppliedDesignCoordinates")?
            .as_array()?
            .clone(),
        "derivedNormalizedCoords": span_face.get("normalizedCoords")?.as_array()?.clone(),
    }))
}
