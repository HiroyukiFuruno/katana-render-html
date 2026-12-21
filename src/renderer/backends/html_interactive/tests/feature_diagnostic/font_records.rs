use super::font_source::catalog_font_record;
use super::layout_runs::layout_runs_for_face;
use std::collections::BTreeMap;

use serde_json::Value;
use std::collections::BTreeSet;

#[derive(Default)]
struct FontRecords {
    hashes: BTreeMap<String, String>,
    sources: BTreeMap<(String, u64), Vec<Value>>,
}

pub(super) fn collect_final_font_records(trees: Vec<&Value>) -> Option<Vec<Value>> {
    let mut records = FontRecords::default();
    for tree in trees {
        records.collect_tree(tree)?;
    }
    (!records.sources.is_empty()).then(|| records.sources.into_values().flatten().collect())
}

impl FontRecords {
    fn collect_tree(&mut self, tree: &Value) -> Option<()> {
        let mut ids = BTreeSet::new();
        for face in tree.get("faces")?.as_array()? {
            if face.get("identity")?.as_str()? != "physical_verified"
                || face.get("glyphCount")?.as_u64()? == 0
            {
                return None;
            }
            let runs = match face.get("faceId") {
                Some(id) => {
                    let id = id.as_str()?;
                    if id.is_empty() || !ids.insert(id) {
                        return None;
                    }
                    layout_runs_for_face(tree, id)?
                }
                None => Vec::new(),
            };
            self.insert(catalog_font_record(face.get("source")?, runs)?)?;
        }
        Some(())
    }

    fn insert(&mut self, record: Value) -> Option<()> {
        let path = record["filePath"].as_str()?.to_owned();
        let hash = record["fileSha256"].as_str()?;
        if self
            .hashes
            .entry(path.clone())
            .or_insert_with(|| hash.to_owned())
            != hash
        {
            return None;
        }
        let key = (path, record["faceIndex"].as_u64()?);
        let sources = self.sources.entry(key).or_default();
        if let Some(existing) = sources
            .iter_mut()
            .find(|old| same_catalog_font_identity(old, &record))
        {
            if *existing != record {
                merge_layout_runs(existing, &record)?;
            }
            return Some(());
        }
        // 同じ物理書体が通常のファイルと共有フォント経由で別名を持つことがある。
        // 二つの参照は、それぞれの描画記録を追跡できる場合だけ別々に残す。
        if !sources.iter().all(|old| distinct_references(old, &record)) {
            return None;
        }
        sources.push(record);
        Some(())
    }
}

fn distinct_references(left: &Value, right: &Value) -> bool {
    let kinds = (left["source"].as_str(), right["source"].as_str());
    matches!(
        kinds,
        (Some("File"), Some("SharedFile")) | (Some("SharedFile"), Some("File"))
    ) && left["family"] != right["family"]
        && [left, right].iter().all(|r| {
            r["layoutRuns"]
                .as_array()
                .is_some_and(|runs| !runs.is_empty())
        })
}

fn same_catalog_font_identity(left: &Value, right: &Value) -> bool {
    [
        "family",
        "source",
        "filePath",
        "faceIndex",
        "fileSha256",
        "scope",
        "selected",
        "fileBytesVerified",
    ]
    .iter()
    .all(|key| left.get(*key) == right.get(*key))
}

fn merge_layout_runs(existing: &mut Value, incoming: &Value) -> Option<()> {
    let incoming_runs = incoming.get("layoutRuns")?.as_array()?;
    let existing_runs = existing
        .as_object_mut()?
        .entry("layoutRuns")
        .or_insert_with(|| Value::Array(Vec::new()))
        .as_array_mut()?;
    existing_runs.extend(incoming_runs.iter().cloned());
    Some(())
}
