use super::{HtmlBrowserError, HtmlBrowserFrame, HtmlBrowserSession, HtmlBrowserSessionState};
use super::{HtmlBrowserSource, HtmlBrowserViewport};

type TestResult<T = ()> = Result<T, String>;

const WIDTH: u32 = 120;
const SMALL_WIDTH: u32 = 70;
const HEIGHT: u32 = 78;
const RGBA_CHANNELS: usize = 4;
const FUTURE_GENERATION_OFFSET: u64 = 2;
const ORIGIN: &str = "https://example.test/resize-backing.html";
const RED_AND_BLUE: &str = "<style>body{margin:0;background:#e01111}\
    @media(max-width:80px){body{background:#1020e0}}</style><p>Resize</p>";

fn viewport(width: u32) -> TestResult<HtmlBrowserViewport> {
    HtmlBrowserViewport::new(width, HEIGHT, 1.0).map_err(|error| error.to_string())
}

fn open(viewport: HtmlBrowserViewport) -> TestResult<HtmlBrowserSession> {
    let source = HtmlBrowserSource::new(RED_AND_BLUE.to_owned(), ORIGIN)
        .map_err(|error| error.to_string())?;
    HtmlBrowserSession::new(source, viewport).map_err(|error| error.to_string())
}

fn frame(session: &HtmlBrowserSession) -> TestResult<&HtmlBrowserFrame> {
    session
        .latest_frame()
        .ok_or_else(|| "a frame must be published".to_owned())
}

#[test]
fn public_shrink_reuses_allocation_and_keeps_owned_previous_snapshot() -> TestResult {
    let mut session = open(viewport(WIDTH)?)?;
    let old = frame(&session)?;
    let old_pointer = old.pixels.as_ptr();
    let old_copy = old.clone();
    let old_pixels = old.pixels.clone();

    let smaller = viewport(SMALL_WIDTH)?;
    session.resize(smaller).map_err(|error| error.to_string())?;
    let (resized, scroll_metrics) = session
        .take_frame_update_with_metrics()
        .ok_or_else(|| "resize must publish the frame and scroll metrics together".to_owned())?;
    assert_eq!(resized.viewport, smaller);
    assert_eq!(resized.pixels.as_ptr(), old_pointer);
    assert!(resized.generation > old_copy.generation);
    assert_eq!(resized.generation, scroll_metrics.generation);
    assert_eq!(resized.origin, old_copy.origin);
    assert_eq!(
        resized.pixels.len(),
        SMALL_WIDTH as usize * HEIGHT as usize * RGBA_CHANNELS
    );
    assert_eq!(old_copy.pixels, old_pixels);
    assert_eq!(old_copy.viewport, viewport(WIDTH)?);
    let resized_pixels = resized.pixels.clone();
    assert!(session.take_frame_update().is_none());
    session.close().map_err(|error| error.to_string())?;

    let direct = open(smaller)?;
    assert_eq!(frame(&direct)?.pixels, resized_pixels);
    Ok(())
}

#[test]
fn invalid_resize_preserves_live_frame_and_update() -> TestResult {
    let mut session = open(viewport(WIDTH)?)?;
    let initial = frame(&session)?;
    let old_pointer = initial.pixels.as_ptr();
    let original = initial.clone();
    let mut invalid = viewport(SMALL_WIDTH)?;
    invalid.width = 0;

    assert!(session.resize(invalid).is_err());
    assert_eq!(session.state(), HtmlBrowserSessionState::Active);
    assert_eq!(session.viewport(), original.viewport);
    let kept = session
        .take_frame_update()
        .ok_or_else(|| "initial frame must remain unread".to_owned())?;
    assert_eq!(kept.generation, original.generation);
    assert_eq!(kept.pixels.as_ptr(), old_pointer);
    assert_eq!(kept.pixels, original.pixels);
    Ok(())
}

#[test]
fn shrink_rejects_stale_generation_and_closes_after_transferring_the_backing() -> TestResult {
    let mut session = open(viewport(WIDTH)?)?;
    let last_frame = session
        .latest_frame
        .as_mut()
        .ok_or_else(|| "initial frame must exist".to_owned())?;
    last_frame.generation += FUTURE_GENERATION_OFFSET;
    match session.resize(viewport(SMALL_WIDTH)?) {
        Err(HtmlBrowserError::StaleFrameGeneration { latest, received }) => {
            assert!(latest > received);
        }
        Err(other) => {
            return Err(format!(
                "expected the stale generation error, got {other:?}"
            ));
        }
        Ok(()) => return Err("a shrinking resize must not publish a stale frame".to_owned()),
    }
    assert_eq!(session.state(), HtmlBrowserSessionState::Closed);
    assert!(!session.has_in_process_runtime());
    assert!(session.latest_frame().is_none());
    assert!(session.take_frame_update_with_metrics().is_none());
    Ok(())
}
