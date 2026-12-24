use super::super::super::HtmlInteractiveSession;
use super::super::support::{TestResult, to_string};
use super::contract::{CatalogOperation, FeatureRequest};
use super::fingerprint::digest;
use super::operation::validate_operation_request;
use crate::renderer::backends::html_browser::{HtmlBrowserSource, HtmlBrowserViewport};
#[cfg(not(target_os = "macos"))]
use serde_json::json;
use std::fs;
use std::path::PathBuf;

impl FeatureRequest {
    pub(super) fn read() -> Result<Option<Self>, String> {
        let Some(input) = std::env::var_os("KRR_HTML_FEATURE_INPUT") else {
            return Ok(None);
        };
        let input = PathBuf::from(input).canonicalize().map_err(to_string)?;
        let source_bytes = fs::read(&input).map_err(to_string)?;
        let operation = read_operation()?;
        let expression = required_feature_env("KRR_HTML_FEATURE_EXPRESSION")?;
        let case_id = required_feature_env("KRR_HTML_FEATURE_CASE")?;
        let nonce = required_feature_env("KRR_HTML_FEATURE_NONCE")?;
        let binary_sha = required_feature_env("KRR_HTML_FEATURE_BINARY_SHA256")?;
        let output = std::env::var_os("KRR_HTML_FEATURE_OUTPUT")
            .map(PathBuf::from)
            .ok_or("missing output")?;
        let width = feature_dimension("KRR_HTML_FEATURE_WIDTH", 1280)?;
        let height = feature_dimension("KRR_HTML_FEATURE_HEIGHT", 900)?;
        Ok(Some(Self {
            input,
            source_sha256: digest(&source_bytes),
            expression,
            case_id,
            nonce,
            binary_sha,
            output,
            width,
            height,
            operation,
        }))
    }

    pub(super) fn session(
        &self,
    ) -> TestResult<(HtmlInteractiveSession, String, serde_json::Value)> {
        let html = self.read_pinned_html()?;
        self.validate_current_binary()?;
        self.validate_requested_operation()?;
        self.start_session(html)
    }

    fn read_pinned_html(&self) -> TestResult<String> {
        let bytes = fs::read(&self.input).map_err(to_string)?;
        if digest(&bytes) != self.source_sha256 {
            return Err("catalog fixture changed after request source pin".into());
        }
        String::from_utf8(bytes).map_err(to_string)
    }

    fn validate_current_binary(&self) -> TestResult {
        let binary_path = std::env::current_exe().map_err(to_string)?;
        let binary_sha = digest(&fs::read(binary_path).map_err(to_string)?);
        if binary_sha != self.binary_sha {
            return Err("requested feature binary SHA does not match current executable".into());
        }
        Ok(())
    }

    fn validate_requested_operation(&self) -> TestResult {
        if let Some(operation) = &self.operation {
            validate_operation_request(operation, self)?;
        }
        Ok(())
    }

    fn start_session(
        &self,
        html: String,
    ) -> TestResult<(HtmlInteractiveSession, String, serde_json::Value)> {
        let origin = url::Url::from_file_path(&self.input).map_err(|()| "invalid origin")?;
        let source = HtmlBrowserSource::new(html.clone(), origin.as_str()).map_err(to_string)?;
        let viewport = HtmlBrowserViewport::new(self.width, self.height, 1.0).map_err(to_string)?;
        #[cfg(target_os = "macos")]
        let (session_result, font_audit) =
            crate::markdown::svg_rasterize::SvgRasterizeOps::with_actual_font_source_audit(|| {
                HtmlInteractiveSession::start(source, viewport)
            })
            .map_err(to_string)?;
        #[cfg(not(target_os = "macos"))]
        let (session_result, font_audit) = (
            HtmlInteractiveSession::start(source, viewport),
            json!({"faces":[],"errors":["passive actual-source audit is available only in the macOS test runtime"],"dropped":0}),
        );
        let session = session_result.map_err(to_string)?;
        Ok((session, html, font_audit))
    }
}

fn required_feature_env(name: &str) -> Result<String, String> {
    std::env::var(name).map_err(to_string)
}

fn feature_dimension(name: &str, default: u32) -> Result<u32, String> {
    match std::env::var(name) {
        Ok(value) => value.parse().map_err(to_string),
        Err(std::env::VarError::NotPresent) => Ok(default),
        Err(error) => Err(to_string(error)),
    }
}

fn read_operation() -> Result<Option<CatalogOperation>, String> {
    match std::env::var("KRR_HTML_FEATURE_OPERATION_JSON") {
        Ok(value) => serde_json::from_str(&value).map(Some).map_err(to_string),
        Err(std::env::VarError::NotPresent) => Ok(None),
        Err(error) => Err(to_string(error)),
    }
}
