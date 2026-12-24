use serde_json::json;

pub(super) fn merge_font_audits(
    mut initial: serde_json::Value,
    mut operation: serde_json::Value,
) -> serde_json::Value {
    let paint_call_offset = initial
        .get("finalGlyphPaintCalls")
        .and_then(serde_json::Value::as_u64)
        .unwrap_or(0);
    offset_paint_calls(&mut operation, "finalGlyphTrees", paint_call_offset);
    offset_paint_calls(&mut operation, "finalGlyphErrors", paint_call_offset);
    merge_audit_arrays(&mut initial, &mut operation, "faces");
    merge_audit_arrays(&mut initial, &mut operation, "errors");
    merge_audit_arrays(&mut initial, &mut operation, "finalGlyphTrees");
    merge_audit_arrays(&mut initial, &mut operation, "finalGlyphErrors");
    merge_audit_arrays(&mut initial, &mut operation, "htmlFontMarkups");
    merge_audit_counters(&mut initial, &operation);
    initial
}

fn merge_audit_counters(initial: &mut serde_json::Value, operation: &serde_json::Value) {
    for key in ["dropped", "finalGlyphDropped", "htmlFontMarkupsDropped"] {
        let initial_count = initial.get(key).and_then(serde_json::Value::as_u64);
        let operation_count = operation.get(key).and_then(serde_json::Value::as_u64);
        initial[key] = match (initial_count, operation_count) {
            (Some(initial), Some(operation)) => json!(initial.saturating_add(operation)),
            _ => serde_json::Value::Null,
        };
    }
    merge_paint_call_count(initial, operation);
}

fn merge_paint_call_count(initial: &mut serde_json::Value, operation: &serde_json::Value) {
    let counts = (
        initial
            .get("finalGlyphPaintCalls")
            .and_then(serde_json::Value::as_u64),
        operation
            .get("finalGlyphPaintCalls")
            .and_then(serde_json::Value::as_u64),
    );
    initial["finalGlyphPaintCalls"] = match counts {
        (Some(initial), Some(operation)) => initial
            .checked_add(operation)
            .map_or(serde_json::Value::Null, |count| json!(count)),
        _ => serde_json::Value::Null,
    };
}

fn offset_paint_calls(audit: &mut serde_json::Value, key: &str, offset: u64) {
    let Some(rows) = audit.get_mut(key).and_then(serde_json::Value::as_array_mut) else {
        return;
    };
    for row in rows {
        if let Some(paint_call) = row.get_mut("paintCall")
            && let Some(value) = paint_call.as_u64()
        {
            *paint_call = value
                .checked_add(offset)
                .map_or(serde_json::Value::Null, |count| json!(count));
        }
    }
}

fn merge_audit_arrays(
    initial: &mut serde_json::Value,
    operation: &mut serde_json::Value,
    key: &str,
) {
    let Some(mut initial_rows) = initial
        .get(key)
        .and_then(serde_json::Value::as_array)
        .cloned()
    else {
        initial[key] = serde_json::Value::Null;
        return;
    };
    let Some(operation_rows) = operation
        .get(key)
        .and_then(serde_json::Value::as_array)
        .cloned()
    else {
        initial[key] = serde_json::Value::Null;
        return;
    };
    initial_rows.extend(operation_rows);
    initial[key] = serde_json::Value::Array(initial_rows);
}

pub(super) fn audit_drop_count(audit: &serde_json::Value) -> u64 {
    audit
        .get("dropped")
        .and_then(serde_json::Value::as_u64)
        .unwrap_or(0)
}
