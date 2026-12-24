use crate::renderer::backends::{
    html_browser::{HtmlBrowserSource, HtmlBrowserViewport},
    html_interactive::{HtmlInteractiveSession, tests::test_error},
};

fn render(button: &str) -> Result<HtmlInteractiveSession, String> {
    let html = format!(
        "<style>body{{margin:0}}button{{display:block;width:100px;height:32px}}</style>{button}"
    );
    let source =
        HtmlBrowserSource::new(&html, "https://example.test/buttons").map_err(test_error)?;
    let viewport = HtmlBrowserViewport::new(160, 80, 1.0).map_err(test_error)?;
    HtmlInteractiveSession::start(source, viewport).map_err(test_error)
}

fn sample(session: &HtmlInteractiveSession, x: usize, y: usize) -> Result<[u8; 4], String> {
    let frame = session.latest_frame().ok_or("missing button frame")?;
    let offset = (y * frame.viewport.width as usize + x) * 4;
    frame
        .pixels
        .get(offset..offset + 4)
        .and_then(|pixel| pixel.try_into().ok())
        .ok_or_else(|| "missing button pixel".into())
}

#[test]
fn disabled_button_paints_native_frame_and_dims_label() -> Result<(), String> {
    let active = render("<button>Save</button>")?;
    let disabled = render("<button disabled>Save</button>")?;
    assert_eq!(sample(&active, 12, 0)?, [118, 118, 118, 255]);
    assert_eq!(sample(&active, 12, 1)?, [239, 239, 239, 255]);
    // Chrome の標準枠は無効時も 1px。各OSの丸め差は枠の1階調だけに留める。
    let edge = sample(&disabled, 12, 0)?;
    assert!(
        matches!(edge, [207, 207, 207, 255] | [208, 208, 208, 255]),
        "{edge:?}"
    );
    assert_eq!(sample(&disabled, 12, 1)?, [238, 238, 238, 255]);
    let darkest = |session: &HtmlInteractiveSession| -> Result<u8, String> {
        let mut minimum = 255;
        for y in 2..30 {
            for x in 5..95 {
                minimum = minimum.min(sample(session, x, y)?[1]);
            }
        }
        Ok(minimum)
    };
    assert!(darkest(&active)? < 100);
    let muted = darkest(&disabled)?;
    assert!((160..220).contains(&muted), "disabled label: {muted}");
    Ok(())
}

#[test]
fn disabled_button_respects_author_frame_and_label() -> Result<(), String> {
    let mut session = render(
        "<button disabled style='border:3px solid #112233;background:#ffcc88;color:#337733'>Save</button>",
    )?;
    assert_eq!(sample(&session, 12, 1)?, [17, 34, 51, 255]);
    assert_eq!(sample(&session, 12, 4)?, [255, 204, 136, 255]);
    assert!(
        session
            .layout()
            .map_err(test_error)?
            .svg
            .contains("#337733")
    );
    Ok(())
}
