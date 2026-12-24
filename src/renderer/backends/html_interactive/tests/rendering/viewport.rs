use super::*;

#[test]
fn percentage_width_reflows_against_resized_viewport() -> TestResult {
    let mut session = start(r#"<main style="width:50%; height:40px; background:#123456"></main>"#)?;
    let initial = session.layout().map_err(to_string)?;
    assert!(
        initial
            .svg
            .contains(r##"<rect x="8" y="8" width="152" height="40" fill="#123456"/>"##),
        "{}",
        initial.svg
    );

    session
        .resize(HtmlBrowserViewport::new(480, 240, 1.0).map_err(to_string)?)
        .map_err(to_string)?;
    let resized = session.layout().map_err(to_string)?;
    assert!(
        resized
            .svg
            .contains(r##"<rect x="8" y="8" width="232" height="40" fill="#123456"/>"##),
        "{}",
        resized.svg
    );
    Ok(())
}

#[test]
fn raster_dimension_mismatch_is_a_typed_runtime_failure() -> TestResult {
    let source = HtmlBrowserSource::new(
        "<body style='margin:0'></body>",
        "https://example.test/docs/index.html",
    )
    .map_err(to_string)?;
    let viewport = HtmlBrowserViewport::new(8193, 1, 1.0).map_err(to_string)?;

    assert!(matches!(
        super::super::super::HtmlInteractiveSession::start(source, viewport),
        Err(HtmlBrowserError::RuntimeFailure { error })
            if error == "interactive raster dimensions are 8192x1, expected 8193x1"
    ));
    Ok(())
}

#[test]
fn session_start_validates_mutated_sources_and_viewports() -> TestResult {
    assert!(matches!(
        super::super::super::HtmlInteractiveSession::start(oversized_source()?, test_viewport()?),
        Err(HtmlBrowserError::SourceTooLarge { .. })
    ));
    assert!(matches!(
        super::super::super::HtmlInteractiveSession::start(
            HtmlBrowserSource::new("<p>frame</p>", "https://example.test/docs/index.html")
                .map_err(to_string)?,
            HtmlBrowserViewport {
                width: 0,
                height: TEST_VIEWPORT_HEIGHT,
                device_scale_factor: 1.0,
            },
        ),
        Err(HtmlBrowserError::InvalidViewport)
    ));
    Ok(())
}

#[test]
fn high_density_viewport_uses_logical_css_layout_and_physical_frame() -> TestResult {
    let source = HtmlBrowserSource::new(
        "<main style='background:#123456'><p>Retina frame</p></main>",
        "https://example.test/docs/index.html",
    )
    .map_err(to_string)?;
    let viewport = HtmlBrowserViewport::new(640, 480, 2.0).map_err(to_string)?;
    let mut session =
        super::super::super::HtmlInteractiveSession::start(source, viewport).map_err(to_string)?;
    let frame = session
        .latest_frame()
        .ok_or_else(|| "retina frame must exist".to_string())?;

    assert_eq!(frame.pixels.len(), 640 * 480 * 4);
    let layout = session.layout().map_err(to_string)?;
    assert!(
        layout
            .svg
            .starts_with(r#"<svg xmlns="http://www.w3.org/2000/svg" xml:space="preserve" width="640" height="480" viewBox="0 0 320 240">"#),
        "{}",
        layout.svg
    );
    Ok(())
}

fn oversized_source() -> TestResult<HtmlBrowserSource> {
    let mut source = HtmlBrowserSource::new("<p>frame</p>", "https://example.test/docs/index.html")
        .map_err(to_string)?;
    source.raw_html = "x".repeat(HTML_BROWSER_MAX_SOURCE_BYTES + 1);
    Ok(source)
}

fn test_viewport() -> TestResult<HtmlBrowserViewport> {
    HtmlBrowserViewport::new(TEST_VIEWPORT_WIDTH, TEST_VIEWPORT_HEIGHT, 1.0).map_err(to_string)
}

const TEST_VIEWPORT_WIDTH: u32 = 320;
const TEST_VIEWPORT_HEIGHT: u32 = 240;
