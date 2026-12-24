use super::{
    HtmlBrowserError, HtmlBrowserFrame, HtmlBrowserPixelFormat, HtmlBrowserSession,
    HtmlBrowserSource, HtmlBrowserViewport,
};
use katana_svg_engine::markdown::svg_rasterize::{
    FontRasterObservation, FontRasterObservationScope, with_cold_interaction_decisions,
    with_known_generic_sans_interaction,
};
use sha2::{Digest, Sha256};

pub(super) const FIXTURE: &str = include_str!(concat!(
    env!("CARGO_MANIFEST_DIR"),
    "/tests/fixtures/html/interaction-fidelity.html"
));
const VIEWPORT_WIDTH: u32 = 1280;
const VIEWPORT_HEIGHT: u32 = 900;
const RGBA_CHANNELS: usize = 4;
const MAX_RASTER_EVENTS: usize = 256;
const MAX_SERIALIZED_EVENT_BYTES: usize = 4096;

pub(super) type RasterObserverScope = FontRasterObservationScope;

pub(super) fn interaction_session() -> Result<HtmlBrowserSession, String> {
    session_from_fixture(FIXTURE)
}

// 既知書体だけを使う診断では文書言語を明示し、端末の優先言語による汎用書体の展開と分離する。
fn generic_sans_fixture() -> String {
    FIXTURE.replacen("<!doctype html>", "<!doctype html><html lang=en>", 1)
}

fn session_from_fixture(html: &str) -> Result<HtmlBrowserSession, String> {
    let source = HtmlBrowserSource::new(html, "https://example.test/interaction-fidelity.html")
        .map_err(browser_error_message)?;
    let viewport = HtmlBrowserViewport::new(VIEWPORT_WIDTH, VIEWPORT_HEIGHT, 1.0)
        .map_err(browser_error_message)?;
    HtmlBrowserSession::new(source, viewport).map_err(browser_error_message)
}

fn browser_error_message(error: HtmlBrowserError) -> String {
    error.to_string()
}

fn frame_pixel_sha(frame: &HtmlBrowserFrame) -> String {
    Sha256::digest(&frame.pixels)
        .iter()
        .map(|byte| format!("{byte:02x}"))
        .collect()
}

pub(super) fn initial_frame_sha(frame: &HtmlBrowserFrame) -> Result<String, String> {
    let expected_bytes =
        expected_frame_bytes(frame).ok_or("initial fixture frame dimensions overflow")?;
    if !has_frame_dimensions(frame, expected_bytes) {
        return Err("initial fixture frame has invalid RGBA dimensions".to_string());
    }
    Ok(frame_pixel_sha(frame))
}

pub(super) fn validate_raster_frame(frame: &HtmlBrowserFrame) -> Result<(), String> {
    let expected_bytes = expected_frame_bytes(frame).ok_or("frame dimensions overflow")?;
    if !has_frame_dimensions(frame, expected_bytes)
        || frame.pixel_format != HtmlBrowserPixelFormat::Rgba8
    {
        return Err("fixture frame is not valid RGBA8888".to_string());
    }
    Ok(())
}

fn expected_frame_bytes(frame: &HtmlBrowserFrame) -> Option<usize> {
    (frame.viewport.width as usize)
        .checked_mul(frame.viewport.height as usize)
        .and_then(|pixels| pixels.checked_mul(RGBA_CHANNELS))
}

fn has_frame_dimensions(frame: &HtmlBrowserFrame, expected_bytes: usize) -> bool {
    frame.viewport.width != 0 && frame.viewport.height != 0 && frame.pixels.len() == expected_bytes
}

pub(super) fn record_raster_phase(
    session: &HtmlBrowserSession,
    observer: &RasterObserverScope,
    phase: &str,
) -> Result<String, String> {
    let frame = session.latest_frame().ok_or("fixture produced no frame")?;
    validate_raster_frame(frame)?;
    let snapshot: FontRasterObservation = observer.snapshot();
    if snapshot.events().is_empty() {
        return Err("actual raster observer recorded no events".to_string());
    }
    let digest = frame_pixel_sha(frame);
    println!(
        "KRR_RASTER_FONT_ROUTES {}",
        serde_json::json!({
            "phase": phase, "retainedEvents": snapshot.events(), "dropped": snapshot.dropped(),
            "maxEvents": MAX_RASTER_EVENTS, "maxSerializedEventBytes": MAX_SERIALIZED_EVENT_BYTES,
            "generation": frame.generation, "width": frame.viewport.width, "height": frame.viewport.height,
            "rgbaBytes": frame.pixels.len(), "pixelSha256": digest,
            "physicalPixelsPersisted": false, "timingAcceptance": false,
        })
    );
    Ok(digest)
}
#[path = "svg_rasterize_html_font_generic_sans_frame_support.rs"]
mod frame_support;
#[path = "svg_rasterize_html_font_generic_sans_frame_tests.rs"]
mod frame_tests;

fn print_initial_frame(frame: &HtmlBrowserFrame, pixel_sha256: &str, decision_count: usize) {
    println!(
        "KRR_INITIAL_FRAME {}",
        serde_json::json!({
            "generation": frame.generation, "width": frame.viewport.width, "height": frame.viewport.height,
            "pixelFormat": format!("{:?}", frame.pixel_format), "rgbaBytes": frame.pixels.len(),
            "pixelSha256": pixel_sha256, "decisionCount": decision_count,
        })
    );
}

#[test]
fn real_interaction_fixture_initial_generic_sans_layout_uses_known_only() -> Result<(), String> {
    assert!(FIXTURE.contains("font: 16px sans-serif"));
    let mut session = with_known_generic_sans_interaction(|| {
        let session = session_from_fixture(&generic_sans_fixture())?;
        assert!(session.latest_frame().is_some());
        Ok(session)
    })?;
    session.close().map_err(browser_error_message)
}

#[test]
fn real_interaction_fixture_cold_initial_records_retained_font_decisions() -> Result<(), String> {
    // 初回の探索経路を観測するため、事前のfont DB取得を行わない。
    let ((mut session, pixel_sha256), decision_count) = with_cold_interaction_decisions(|| {
        let session = interaction_session()?;
        let frame = session
            .latest_frame()
            .ok_or("cold initial fixture session produced no frame")?;
        let pixel_sha256 = initial_frame_sha(frame)?;
        Ok((session, pixel_sha256))
    })?;
    let frame = session
        .latest_frame()
        .ok_or("cold initial fixture session produced no frame")?;
    print_initial_frame(frame, &pixel_sha256, decision_count);
    session.close().map_err(browser_error_message)
}

#[test]
fn real_interaction_initial_and_cache_warm_records_retained_raster_font_routes()
-> Result<(), String> {
    let mut first_frame = None;
    for phase in ["initial_session", "cache_warm_second_session"] {
        // 実描画の選択だけを観測するため、DB取得や人工SVGを事前に実行しない。
        let observer = RasterObserverScope::enter();
        let mut session = interaction_session()?;
        let result = record_raster_phase(&session, &observer, phase);
        let closed = session.close().map_err(|error| error.to_string());
        let digest = result?;
        closed?;
        if let Some(previous) = first_frame.replace(digest.clone()) {
            assert_eq!(digest, previous, "cache changed the fixture pixels");
        }
    }
    Ok(())
}

#[path = "svg_rasterize_html_font_generic_sans_file_shared_diagnostic_tests.rs"]
mod file_shared_stage_diagnostic_tests;
