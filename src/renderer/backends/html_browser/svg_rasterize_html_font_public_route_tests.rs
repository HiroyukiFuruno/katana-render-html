use super::{
    HtmlBrowserSession, HtmlBrowserSessionState, HtmlBrowserSource, HtmlBrowserViewport,
    HtmlRuntime,
};
use katana_svg_engine::markdown::svg_rasterize::{
    FontRasterObservationScope as Scope, SvgRasterizeOps,
};
use sha2::{Digest, Sha256};
use std::collections::BTreeMap;
use tiny_skia::BYTES_PER_PIXEL;

#[path = "svg_rasterize_html_font_public_route_phases.rs"]
mod phases;

const FIXTURE: &str = include_str!(concat!(
    env!("CARGO_MANIFEST_DIR"),
    "/tests/fixtures/html/interaction-fidelity.html"
));
const FIXTURE_WIDTH: u32 = 1280;
const FIXTURE_HEIGHT: u32 = 900;

fn fixture_viewport() -> Result<HtmlBrowserViewport, String> {
    HtmlBrowserViewport::new(FIXTURE_WIDTH, FIXTURE_HEIGHT, 1.0).map_err(|e| e.to_string())
}

fn pixel_sha(pixels: &[u8]) -> String {
    Sha256::digest(pixels)
        .iter()
        .map(|byte| format!("{byte:02x}"))
        .collect()
}

fn record_phase(phase: &str, session: &HtmlBrowserSession, observer: &Scope) -> Result<(), String> {
    assert_eq!(session.state(), HtmlBrowserSessionState::Active);
    let frame = session.latest_frame().ok_or("fixture frame missing")?;
    assert_eq!((frame.viewport.width, frame.viewport.height), (1280, 900));
    assert_eq!(frame.pixels.len(), 1280 * 900 * 4);
    let (rgba, _) = frame.pixels.as_chunks::<BYTES_PER_PIXEL>();
    assert!(rgba.iter().any(|pixel| pixel[3] > 0));
    let snapshot = observer.snapshot();
    let (counts, selections) = route_events(snapshot.events());
    assert!(snapshot.complete(), "observer evidence must be complete");
    println!(
        "KRR_PUBLIC_FIXTURE_FONT_ROUTES {}",
        serde_json::json!({
            "phase": phase, "eventCounts": counts, "selectorCount": selections.len(),
            "usvgSelectorsObserved": !selections.is_empty(), "selections": selections,
            "events": snapshot.events(), "dropped": 0,
            "generation": frame.generation, "scrollY": frame.scroll_y,
            "contentHeight": frame.content_height, "pixelSha256": pixel_sha(&frame.pixels),
            "operationCounters": snapshot.operation_counters(),
            "timingAcceptance": false,
        })
    );
    Ok(())
}

fn route_events(events: &[serde_json::Value]) -> (BTreeMap<String, usize>, Vec<serde_json::Value>) {
    let mut counts = BTreeMap::<String, usize>::new();
    let mut selections = Vec::new();
    for event in events {
        let key = serde_json::json!([event["stage"], event["route"], event["reason"]]).to_string();
        *counts.entry(key).or_default() += 1;
        if event["stage"] == "selector" {
            selections.push(event.clone());
        }
    }
    (counts, selections)
}

#[test]
fn public_fixture_five_phases_observe_raster_font_routes() -> Result<(), String> {
    let viewport = fixture_viewport()?;
    let origin = format!(
        "file:///krr-performance/{}.html",
        pixel_sha(FIXTURE.as_bytes())
    );
    let source = || HtmlBrowserSource::new(FIXTURE, &origin).map_err(|e| e.to_string());
    let mut session = phases::cold_open(&source, viewport)?;
    phases::warm_open(&source, viewport)?;
    phases::re_display(&mut session)?;
    let max_scroll = phases::max_scroll(&session, viewport)?;
    phases::full_y(&mut session, max_scroll)?;
    phases::scroll_top_control(&mut session, max_scroll)?;
    phases::post_operation(&mut session)?;
    phases::close_control(&mut session, "final_close")?;
    assert_eq!(session.state(), HtmlBrowserSessionState::Closed);
    Ok(())
}

#[test]
fn public_phases_reject_operations_after_real_session_closes() -> Result<(), String> {
    let viewport = fixture_viewport()?;
    let source = HtmlBrowserSource::new(FIXTURE, "https://example.test/fixture.html")
        .map_err(|e| e.to_string())?;
    let mut session = HtmlRuntime
        .open(source, viewport)
        .map_err(|e| e.to_string())?;
    session.close().map_err(|e| e.to_string())?;
    assert!(phases::re_display(&mut session).is_err());
    assert_eq!(
        phases::max_scroll(&session, viewport).err().as_deref(),
        Some("initial frame missing")
    );
    assert_eq!(
        phases::full_y(&mut session, 1.0).err().as_deref(),
        Some("scroll frame missing")
    );
    assert_eq!(
        phases::post_operation(&mut session).err().as_deref(),
        Some("operation frame missing")
    );
    assert!(phases::scroll_top_control(&mut session, 1.0).is_err());
    Ok(())
}

#[test]
fn public_full_scroll_preserves_script_failure_and_releases_observer() -> Result<(), String> {
    let (mut session, viewport) = open_failure_fixture(
        r#"<body style="height: 2400px">
        <div id="marker" style="position:absolute; top:1000px; height:40px">Marker</div>
        <script>
        new IntersectionObserver((entries) => {
            if (entries.some((entry) => entry.isIntersecting)) {
                throw new Error("font-route scroll observer failed");
            }
        }).observe(document.getElementById("marker"));
        </script>"#,
    )?;
    let max_scroll = phases::max_scroll(&session, viewport)?;
    assert!(max_scroll > 0.0);
    let result = phases::full_y(&mut session, max_scroll);
    assert!(result.is_err_and(|error| error.contains("font-route scroll observer failed")));
    assert!(!SvgRasterizeOps::font_work_enabled());
    session.close().map_err(|error| error.to_string())
}

#[test]
fn public_click_preserves_script_failure_and_releases_observer() -> Result<(), String> {
    let (mut session, _) = open_failure_fixture(
        r#"<button id="target" style="position:absolute; left:50px; top:50px; width:150px; height:150px">Click</button>
        <script>
        document.getElementById("target").addEventListener("click", () => {
            throw new Error("font-route click handler failed");
        });
        </script>"#,
    )?;
    let result = phases::post_operation(&mut session);
    assert!(result.is_err_and(|error| error.contains("font-route click handler failed")));
    assert!(!SvgRasterizeOps::font_work_enabled());
    session.close().map_err(|error| error.to_string())
}

fn open_failure_fixture(html: &str) -> Result<(HtmlBrowserSession, HtmlBrowserViewport), String> {
    let source = HtmlBrowserSource::new(html, "https://example.test/font-route-error.html")
        .map_err(|error| error.to_string())?;
    let viewport = fixture_viewport()?;
    let session = HtmlBrowserSession::new(source, viewport).map_err(|error| error.to_string())?;
    Ok((session, viewport))
}

#[test]
fn public_open_phases_propagate_source_and_viewport_errors() -> Result<(), String> {
    let malformed_origin = || {
        HtmlBrowserSource::new(FIXTURE, "/missing-scheme.html").map_err(|error| error.to_string())
    };
    let source_error = malformed_origin()
        .err()
        .ok_or("relative origin was accepted")?;
    assert_open_phase_error(&malformed_origin, fixture_viewport()?, &source_error);

    let source = || {
        HtmlBrowserSource::new("<html></html>", "https://example.test/fixture.html")
            .map_err(|error| error.to_string())
    };
    let viewport = HtmlBrowserViewport::new(8193, 1, 1.0).map_err(|error| error.to_string())?;
    let open_error = HtmlRuntime
        .open(source()?, viewport)
        .err()
        .ok_or("viewport beyond the raster width was accepted")?
        .to_string();
    assert_open_phase_error(&source, viewport, &open_error);
    Ok(())
}

fn assert_open_phase_error(
    source: &impl Fn() -> Result<HtmlBrowserSource, String>,
    viewport: HtmlBrowserViewport,
    expected: &str,
) {
    assert_eq!(
        phases::cold_open(source, viewport).err().as_deref(),
        Some(expected)
    );
    assert!(!SvgRasterizeOps::font_work_enabled());
    assert_eq!(
        phases::warm_open(source, viewport).err().as_deref(),
        Some(expected)
    );
    assert!(!SvgRasterizeOps::font_work_enabled());
}
