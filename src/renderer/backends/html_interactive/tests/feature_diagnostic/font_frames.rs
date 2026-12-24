use super::font_records::collect_final_font_records;
use super::font_source::catalog_font_record;
use serde_json::json;

pub(super) fn catalog_font_provenance(font_audit: &serde_json::Value) -> serde_json::Value {
    let Some(records) = final_frame_font_records(font_audit) else {
        return json!([]);
    };
    json!(records)
}

fn final_frame_font_records(font_audit: &serde_json::Value) -> Option<Vec<serde_json::Value>> {
    let trees = font_audit.get("finalGlyphTrees")?.as_array()?;
    let selected_trees = final_paint_trees(font_audit, trees)?;
    collect_final_font_records(selected_trees)
}

fn final_paint_trees<'a>(
    audit: &serde_json::Value,
    trees: &'a [serde_json::Value],
) -> Option<Vec<&'a serde_json::Value>> {
    let paint_call = latest_root_paint_call(trees)?;
    if !final_paint_audit_is_complete(audit, paint_call)? {
        return None;
    }
    let selected = trees
        .iter()
        .filter(|tree| {
            tree.get("paintCall").and_then(serde_json::Value::as_u64) == Some(paint_call)
        })
        .collect::<Vec<_>>();
    valid_final_tree_paths(&selected).then_some(selected)
}

fn latest_root_paint_call(trees: &[serde_json::Value]) -> Option<u64> {
    trees
        .iter()
        .filter(|tree| tree.get("treePath").and_then(serde_json::Value::as_str) == Some("root"))
        .filter_map(|tree| tree.get("paintCall").and_then(serde_json::Value::as_u64))
        .max()
}

fn final_paint_audit_is_complete(audit: &serde_json::Value, paint_call: u64) -> Option<bool> {
    Some(
        audit
            .get("finalGlyphPaintCalls")
            .and_then(serde_json::Value::as_u64)
            == Some(paint_call)
            && audit.get("finalGlyphErrors")?.as_array()?.is_empty()
            && audit
                .get("finalGlyphDropped")
                .and_then(serde_json::Value::as_u64)
                == Some(0),
    )
}

fn valid_final_tree_paths(trees: &[&serde_json::Value]) -> bool {
    trees
        .iter()
        .filter(|tree| tree_path(tree) == Some("root"))
        .count()
        == 1
        && trees.iter().all(|tree| {
            tree_path(tree).is_some_and(|path| path == "root" || path.starts_with("root/"))
        })
}

fn tree_path(tree: &serde_json::Value) -> Option<&str> {
    tree.get("treePath").and_then(serde_json::Value::as_str)
}

pub(super) fn catalog_font_audit_complete(
    audit: &serde_json::Value,
    physical_faces: &serde_json::Value,
) -> bool {
    let Some(faces) = audit.get("faces").and_then(serde_json::Value::as_array) else {
        return false;
    };
    let Some(errors) = audit.get("errors").and_then(serde_json::Value::as_array) else {
        return false;
    };
    let Some(dropped) = audit.get("dropped").and_then(serde_json::Value::as_u64) else {
        return false;
    };
    !faces.is_empty()
        && errors.is_empty()
        && dropped == 0
        && faces
            .iter()
            .all(|face| catalog_font_record(face, Vec::new()).is_some())
        && final_glyph_audit_complete(audit)
        && physical_faces
            .as_array()
            .is_some_and(|records| !records.is_empty())
}

fn final_glyph_audit_complete(audit: &serde_json::Value) -> bool {
    audit
        .get("finalGlyphErrors")
        .and_then(serde_json::Value::as_array)
        .is_some_and(Vec::is_empty)
        && audit
            .get("finalGlyphDropped")
            .and_then(serde_json::Value::as_u64)
            == Some(0)
}
