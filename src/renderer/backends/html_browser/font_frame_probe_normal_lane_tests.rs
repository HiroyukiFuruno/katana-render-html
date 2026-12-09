use katana_render_support::test_support::probe_io::{TempProbeDirectory, sha256};
use katana_render_support::test_support::probe_process::run_exact_probe;
use serde_json::{Value, json};
use std::path::Path;

type TestResult<T> = Result<T, Box<dyn std::error::Error>>;
const FRAME_MODULE: &str = "font_frame_css_equivalence_tests::frame_diagnostic";

const HTML: &str = "<!doctype html><html><body><h1 style='font-family:sans-serif;font-weight:700'>Example heading</h1><p style='font-family:sans-serif'>Example body</p></body></html>";
const NO_TEXT_HTML: &str = "<!doctype html><html><body><div style='width:80px;height:40px;background:red'></div></body></html>";

#[test]
fn html_frame_and_glyph_audit_run_in_normal_lane() -> TestResult<()> {
    check_frame("ignored_html_frame_and_font_audit_are_saved_together", true)
}

#[test]
fn html_frame_without_glyph_requirement_runs_in_normal_lane() -> TestResult<()> {
    check_frame(
        "ignored_html_frame_is_saved_without_glyph_requirement",
        false,
    )
}

fn check_frame(case: &str, require_glyphs: bool) -> TestResult<()> {
    let directory = TempProbeDirectory::create(Path::new(env!("CARGO_MANIFEST_DIR")))?;
    let input = directory.file("frame-input.html");
    let output = directory.file("frame-output");
    let request = directory.file("frame-request.json");
    let html = if require_glyphs { HTML } else { NO_TEXT_HTML };
    std::fs::write(&input, html)?;
    let source_sha = sha256(html.as_bytes());
    write_frame_request(&request, &input, &output, &source_sha)?;
    run_exact_probe(
        &format!("{FRAME_MODULE}::{case}"),
        &[("KRR_HTML_FONT_AUDIT_REQUEST", &request)],
    )?;
    validate_frame(&output, &source_sha, require_glyphs)
}

fn write_frame_request(request: &Path, input: &Path, output: &Path, sha: &str) -> TestResult<()> {
    let value = json!({"input": input, "output": output, "width": 320, "height": 180,
                       "expected_source_sha256": sha});
    std::fs::write(request, serde_json::to_vec(&value)?)?;
    Ok(())
}

fn validate_frame(output: &Path, source_sha: &str, require_glyphs: bool) -> TestResult<()> {
    let report: Value = serde_json::from_slice(&std::fs::read(output.join("report.json"))?)?;
    assert_eq!(report["sourceSha256"], source_sha);
    assert_eq!(report["formalAcceptance"], false);
    assert_eq!(
        (
            report["viewport"]["width"].as_u64(),
            report["viewport"]["height"].as_u64()
        ),
        (Some(320), Some(180))
    );
    let png = image::load_from_memory(&std::fs::read(output.join("frame.png"))?)?.to_rgba8();
    assert_eq!((png.width(), png.height()), (320, 180));
    assert!(png.pixels().any(|pixel| pixel[3] != 0));
    assert_eq!(report["rgbaSha256"], sha256(png.as_raw()));
    check_svg_sha(output, "render-input.svg", &report["renderInputSvgSha256"])?;
    check_svg_sha(output, "resolved-svg.svg", &report["resolvedSvgSha256"])?;
    validate_glyph_audit(&report["audit"], require_glyphs)
}

fn check_svg_sha(output: &Path, name: &str, expected: &Value) -> TestResult<()> {
    let bytes = std::fs::read(output.join(name))?;
    assert_eq!(*expected, sha256(&bytes));
    Ok(())
}

fn validate_glyph_audit(audit: &Value, require_glyphs: bool) -> TestResult<()> {
    assert!(
        audit["finalGlyphPaintCalls"]
            .as_u64()
            .is_some_and(|count| count > 0)
    );
    let trees = audit["finalGlyphTrees"]
        .as_array()
        .ok_or("glyph trees missing")?;
    assert!(!trees.is_empty());
    let glyphs = trees
        .iter()
        .flat_map(|tree| tree["faces"].as_array().into_iter().flatten())
        .filter_map(|face| face["glyphCount"].as_u64())
        .sum::<u64>();
    assert_eq!(glyphs > 0, require_glyphs);
    Ok(())
}
