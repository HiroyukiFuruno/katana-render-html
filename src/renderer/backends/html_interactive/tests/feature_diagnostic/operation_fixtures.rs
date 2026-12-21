use super::contract::{CatalogOperation, CatalogViewport, FeatureRequest};
use super::fingerprint::digest;
use std::path::PathBuf;

pub(super) const ASYNC_FIXTURE: &[u8] = include_bytes!(concat!(
    env!("CARGO_MANIFEST_DIR"),
    "/tests/fixtures/html/aspects/script-async.html"
));

pub(super) fn async_operation() -> CatalogOperation {
    CatalogOperation {
        schema: "krr-html84-operation-v1".to_owned(),
        condition_id: "async/expected-state/1280x900@1".to_owned(),
        case_id: "async".to_owned(),
        boundary_state: "expected-state".to_owned(),
        operation_kind: "script-await-timer-microtask".to_owned(),
        target_selector: None,
        viewport: CatalogViewport {
            width: 1280,
            height: 900,
            scale: 1.0,
        },
    }
}

pub(super) fn async_request() -> Result<FeatureRequest, String> {
    let input = PathBuf::from(env!("CARGO_MANIFEST_DIR"))
        .join("tests/fixtures/html/aspects/script-async.html")
        .canonicalize()
        .map_err(|error| error.to_string())?;
    Ok(FeatureRequest {
        input,
        source_sha256: digest(ASYNC_FIXTURE),
        expression: "document.querySelector('#state').textContent".to_owned(),
        case_id: "async".to_owned(),
        nonce: "test-nonce".to_owned(),
        binary_sha: "test-binary".to_owned(),
        output: PathBuf::from("test-output"),
        width: 1280,
        height: 900,
        operation: None,
    })
}

pub(super) fn all_toc_operation(target_selector: &str) -> CatalogOperation {
    CatalogOperation {
        schema: "krr-html84-operation-v1".to_owned(),
        condition_id: "navigation/all-toc-links/1280x900@1".to_owned(),
        case_id: "navigation".to_owned(),
        boundary_state: "all-toc-links".to_owned(),
        operation_kind: "navigation-all-pointer-clicks".to_owned(),
        target_selector: Some(target_selector.to_owned()),
        viewport: CatalogViewport {
            width: 1280,
            height: 900,
            scale: 1.0,
        },
    }
}
