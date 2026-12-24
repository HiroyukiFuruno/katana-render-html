use super::super::support::{TestResult, to_string};
use sha2::{Digest, Sha256};
use std::fs;

pub(super) fn html_hash(html: &str) -> String {
    digest(html.as_bytes())
}

pub(super) fn digest(bytes: &[u8]) -> String {
    Sha256::digest(bytes)
        .iter()
        .map(|byte| format!("{byte:02x}"))
        .collect()
}

pub(super) fn current_feature_binary_sha() -> TestResult<String> {
    let binary_path = std::env::current_exe().map_err(to_string)?;
    Ok(digest(&fs::read(binary_path).map_err(to_string)?))
}

pub(super) fn is_sha256(value: &str) -> bool {
    value.len() == 64
        && value
            .bytes()
            .all(|byte| byte.is_ascii_digit() || (b'a'..=b'f').contains(&byte))
}
