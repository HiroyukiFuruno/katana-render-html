use super::{
    HtmlBrowserPixelFormat, HtmlBrowserSession, RasterObserverScope, generic_sans_fixture,
    session_from_fixture,
};
use katana_svg_engine::markdown::svg_rasterize::{
    FontSourceCaptureMode as Mode,
    file_shared_diagnostic::{self, FrameRecord},
};
use std::time::Instant;

const WIDTH: u32 = 1280;
const HEIGHT: u32 = 900;
const RGBA_CHANNELS: usize = 4;

fn observe_session(mode: Mode) -> Result<FrameRecord, String> {
    let observer = RasterObserverScope::enter();
    let started = matches!(mode, Mode::Measure).then(Instant::now);
    let mut session = session_from_fixture(&generic_sans_fixture())?;
    let session_ns = elapsed(started);
    let (pixels, sha) = frame_payload(&session)?;
    let close_started = matches!(mode, Mode::Measure).then(Instant::now);
    session.close().map_err(|error| error.to_string())?;
    let close_ns = elapsed(close_started);
    let drop_started = matches!(mode, Mode::Measure).then(Instant::now);
    drop(session);
    let drop_ns = elapsed(drop_started);
    let snapshot = observer.snapshot();
    FrameRecord::from_session(pixels, sha, snapshot, [session_ns, close_ns, drop_ns])
}
fn frame_payload(session: &HtmlBrowserSession) -> Result<(Vec<u8>, String), String> {
    let frame = session.latest_frame().ok_or("fixture produced no frame")?;
    let bytes = (WIDTH as usize)
        .checked_mul(HEIGHT as usize)
        .and_then(|size| size.checked_mul(RGBA_CHANNELS))
        .ok_or("RGBA length overflow")?;
    if frame.viewport.width != WIDTH
        || frame.viewport.height != HEIGHT
        || frame.pixels.len() != bytes
        || frame.pixel_format != HtmlBrowserPixelFormat::Rgba8
    {
        return Err("invalid complete RGBA8 fixture frame".into());
    }
    Ok((frame.pixels.clone(), super::initial_frame_sha(frame)?))
}
fn elapsed(started: Option<Instant>) -> u128 {
    started.map_or(0, |started| started.elapsed().as_nanos())
}

#[test]
fn diagnostic_rejects_an_otherwise_valid_file_arm_with_a_dropped_event() -> Result<(), String> {
    file_shared_diagnostic::diagnostic_rejects_an_otherwise_valid_file_arm_with_a_dropped_event(
        observe_session,
    )
}

#[test]
fn diagnose_real_interaction_file_vs_sharedfile_stage_costs() -> Result<(), String> {
    file_shared_diagnostic::diagnose_real_interaction_file_vs_sharedfile_stage_costs(
        &generic_sans_fixture(),
        observe_session,
    )
}

#[test]
fn actual_file_shared_capture_validators_reject_missing_provenance_and_live_owners()
-> Result<(), String> {
    file_shared_diagnostic::actual_file_shared_capture_validators_reject_missing_provenance_and_live_owners(observe_session)
}

#[test]
fn actual_shared_audit_rejects_additional_boundary_mutations() -> Result<(), String> {
    file_shared_diagnostic::actual_shared_audit_rejects_additional_boundary_mutations(
        observe_session,
    )
}
