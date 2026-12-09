use super::{HtmlBrowserSession, HtmlBrowserSource, HtmlBrowserViewport};
use katana_svg_engine::markdown::svg_rasterize::with_known_arial_interaction;

const INTERACTION_FIXTURE: &str = include_str!(concat!(
    env!("CARGO_MANIFEST_DIR"),
    "/tests/fixtures/html/interaction-fidelity.html"
));

#[test]
fn interaction_fixture_initial_layout_uses_known_arial() -> Result<(), String> {
    let mut session = with_known_arial_interaction(|| {
        let source = HtmlBrowserSource::new(
            INTERACTION_FIXTURE,
            "https://example.test/interaction-fidelity.html",
        )
        .map_err(|error| error.to_string())?;
        let viewport =
            HtmlBrowserViewport::new(1280, 900, 1.0).map_err(|error| error.to_string())?;
        let session =
            HtmlBrowserSession::new(source, viewport).map_err(|error| error.to_string())?;
        assert!(session.latest_frame().is_some());
        Ok(session)
    })?;
    session.close().map_err(|error| error.to_string())
}
