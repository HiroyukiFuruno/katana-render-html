use super::contract::MAX_JS_SAFE_INTEGER;
use super::fingerprint::is_sha256;
use serde_json::json;

pub(super) fn catalog_font_record(
    face: &serde_json::Value,
    layout_runs: Vec<serde_json::Value>,
) -> Option<serde_json::Value> {
    let family = face.get("families")?.as_array()?.first()?.as_str()?;
    let source = face.get("kind")?.as_str()?;
    let file_path = face.get("path")?.as_str()?;
    let face_index = face.get("index")?.as_u64()?;
    let file_sha = face.get("bytes_sha256")?.as_str()?;
    if family.is_empty()
        || source.is_empty()
        || !std::path::Path::new(file_path).is_absolute()
        || !is_sha256(file_sha)
        || face_index > MAX_JS_SAFE_INTEGER
    {
        return None;
    }
    let mut record = json!({
        "family":family, "source":source, "filePath":file_path, "faceIndex":face_index,
        "fileSha256":file_sha, "scope":"capture", "selected":true, "fileBytesVerified":true
    });
    if !layout_runs.is_empty() {
        record["layoutRuns"] = serde_json::Value::Array(layout_runs);
    }
    Some(record)
}
