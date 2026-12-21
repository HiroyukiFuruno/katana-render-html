pub(super) fn final_span_uses_face(
    trees: &[serde_json::Value],
    weight: u64,
    postscript: &str,
) -> bool {
    final_span_uses_face_matching(trees, weight, |name| name == postscript, &[], |_| true)
}

pub(super) fn final_span_uses_face_prefix(
    trees: &[serde_json::Value],
    weight: u64,
    prefix: &str,
) -> bool {
    let Some(actual_wght) = u16::try_from(weight).ok().map(f32::from) else {
        return false;
    };
    final_span_uses_face_matching(
        trees,
        weight,
        |name| name.starts_with(prefix),
        &[("wght", actual_wght)],
        |_| true,
    )
}

pub(super) fn final_span_uses_face_matching(
    trees: &[serde_json::Value],
    weight: u64,
    matches_name: impl Fn(&str) -> bool,
    expected_axes: &[(&str, f32)],
    matches_span: impl Fn(&serde_json::Value) -> bool,
) -> bool {
    trees.iter().any(|tree| {
        tree_has_weighted_face(tree, weight, &matches_name, expected_axes, &matches_span)
    })
}

fn tree_has_weighted_face(
    tree: &serde_json::Value,
    weight: u64,
    matches_name: &impl Fn(&str) -> bool,
    expected_axes: &[(&str, f32)],
    matches_span: &impl Fn(&serde_json::Value) -> bool,
) -> bool {
    let Some(faces) = tree["faces"].as_array() else {
        return false;
    };
    faces.iter().any(|face| {
        face["glyphCount"].as_u64().is_some_and(|count| count > 0)
            && face["source"]["post_script_name"]
                .as_str()
                .is_some_and(matches_name)
            && tree_span_uses_face(tree, &face["faceId"], weight, expected_axes, matches_span)
    })
}

fn tree_span_uses_face(
    tree: &serde_json::Value,
    face_id: &serde_json::Value,
    weight: u64,
    expected_axes: &[(&str, f32)],
    matches_span: &impl Fn(&serde_json::Value) -> bool,
) -> bool {
    tree["textSpans"].as_array().is_some_and(|spans| {
        spans.iter().any(|span| {
            matches_span(span)
                && span["requested"]["weight"] == weight
                && span["glyphCount"].as_u64().is_some_and(|count| count > 0)
                && expected_axes
                    .iter()
                    .all(|&(tag, value)| span_has_variation(span, tag, value))
                && span["faces"].as_array().is_some_and(|faces| {
                    faces
                        .iter()
                        .any(|span_face| span_face["faceId"] == *face_id)
                })
        })
    })
}

fn span_has_variation(span: &serde_json::Value, tag: &str, expected: f32) -> bool {
    span["layoutVariations"]
        .as_array()
        .is_some_and(|variations| {
            variations.iter().any(|variation| {
                variation["tag"] == tag && variation["value"].as_f64() == Some(f64::from(expected))
            })
        })
}
