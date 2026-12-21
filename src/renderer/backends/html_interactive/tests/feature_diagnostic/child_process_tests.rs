use super::fingerprint::html_hash;

use serde_json::json;
use sha2::{Digest, Sha256};
use std::path::{Path, PathBuf};
use std::process::{Command, Output};
use std::time::{SystemTime, UNIX_EPOCH};

const FEATURE_TEST_NAME: &str = "renderer::backends::html_interactive::tests::feature_diagnostic::writes_fixture_feature_state_interactive";

fn child_workspace() -> Result<PathBuf, String> {
    let stamp = SystemTime::now()
        .duration_since(UNIX_EPOCH)
        .map_err(|error| error.to_string())?
        .as_nanos();
    let path = std::env::temp_dir().join(format!(
        "krr-feature-diagnostic-{}-{stamp}",
        std::process::id()
    ));
    std::fs::create_dir(&path).map_err(|error| error.to_string())?;
    Ok(path)
}

fn current_binary_sha() -> Result<String, String> {
    let bytes = std::fs::read(std::env::current_exe().map_err(|error| error.to_string())?)
        .map_err(|error| error.to_string())?;
    Ok(Sha256::digest(bytes)
        .iter()
        .map(|byte| format!("{byte:02x}"))
        .collect())
}

fn run_feature_child(
    input: &Path,
    output: &Path,
    expression: &str,
    binary_sha: &str,
) -> Result<Output, String> {
    Command::new(std::env::current_exe().map_err(|error| error.to_string())?)
        .args(["--exact", FEATURE_TEST_NAME, "--nocapture"])
        .env("KRR_HTML_FEATURE_INPUT", input)
        .env("KRR_HTML_FEATURE_OUTPUT", output)
        .env("KRR_HTML_FEATURE_EXPRESSION", expression)
        .env("KRR_HTML_FEATURE_CASE", "input-state:filled")
        .env("KRR_HTML_FEATURE_NONCE", "child-test-nonce")
        .env("KRR_HTML_FEATURE_BINARY_SHA256", binary_sha)
        .env("KRR_HTML_FEATURE_WIDTH", "320")
        .env("KRR_HTML_FEATURE_HEIGHT", "240")
        .output()
        .map_err(|error| error.to_string())
}

fn assert_feature_output(output: &Path, html: &str, binary_sha: &str) -> Result<(), String> {
    let report: serde_json::Value =
        serde_json::from_slice(&std::fs::read(output).map_err(|error| error.to_string())?)
            .map_err(|error| error.to_string())?;
    let capture = PathBuf::from(
        report["capturePath"]
            .as_str()
            .ok_or("capture path missing")?,
    );
    let png = std::fs::read(capture).map_err(|error| error.to_string())?;
    let png_sha = Sha256::digest(&png);
    let decoded = image::load_from_memory(&png).map_err(|error| error.to_string())?;
    assert_eq!((decoded.width(), decoded.height()), (320, 240));
    assert_eq!(report["htmlSha256"], json!(html_hash(html)));
    assert_eq!(report["executionNonce"], "child-test-nonce");
    assert_eq!(report["binarySha256"], binary_sha);
    assert_eq!(report["caseId"], "input-state:filled");
    assert_eq!(report["state"]["value"], "架空の名称");
    let expected_sha = png_sha
        .iter()
        .map(|byte| format!("{byte:02x}"))
        .collect::<String>();
    assert_eq!(report["captureSha256"], expected_sha);
    assert!(!png_sha.is_empty());
    Ok(())
}

#[test]
fn child_process_writes_state_png_and_provenance_for_post_operation() -> Result<(), String> {
    let workspace = child_workspace()?;
    let input = workspace.join("fixture.html");
    let output = workspace.join("feature.json");
    let html = "<input id=name><button id=save>Save</button>";
    std::fs::write(&input, html).map_err(|error| error.to_string())?;
    let binary_sha = current_binary_sha()?;
    let child = run_feature_child(
        &input,
        &output,
        "({value:document.querySelector('#name').value})",
        &binary_sha,
    )?;
    if !child.status.success() {
        return Err(format!(
            "feature child failed: {}",
            String::from_utf8_lossy(&child.stderr)
        ));
    }
    assert_feature_output(&output, html, &binary_sha)?;
    std::fs::remove_dir_all(workspace).map_err(|error| error.to_string())?;
    Ok(())
}

#[test]
fn child_process_reports_invalid_input_and_state_without_output() -> Result<(), String> {
    let workspace = child_workspace()?;
    let missing = workspace.join("missing.html");
    let output = workspace.join("invalid.json");
    let binary_sha = current_binary_sha()?;
    let child = run_feature_child(&missing, &output, "true", &binary_sha)?;
    assert!(!child.status.success());
    assert!(!output.exists());

    let input = workspace.join("fixture.html");
    std::fs::write(&input, "<p>valid</p>").map_err(|error| error.to_string())?;
    let child = run_feature_child(&input, &output, "missingVariable.value", &binary_sha)?;
    assert!(!child.status.success());
    assert!(!output.exists());
    std::fs::remove_dir_all(workspace).map_err(|error| error.to_string())?;
    Ok(())
}
