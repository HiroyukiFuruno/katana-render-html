use crate::{HtmlBrowserSession, HtmlBrowserSource, HtmlBrowserViewport};

const VIEWPORT_WIDTH: u32 = 240;
const VIEWPORT_HEIGHT: u32 = 160;
const CHANNEL_COUNT: usize = 4;

#[test]
fn vertical_inset_clip_keeps_the_following_paragraph_visible() -> Result<(), String> {
    for mode in ["vertical-rl", "vertical-lr"] {
        let control = open_case(mode, false)?;
        let control_frame = frame(&control)?;
        let control_red = colored_pixels(control_frame, Color::Red);
        let control_blue = colored_pixels(control_frame, Color::Blue);
        assert!(
            !control_red.is_empty(),
            "control red text missing in {mode}"
        );
        assert!(
            !control_blue.is_empty(),
            "control blue text missing in {mode}"
        );

        let clipped = open_case(mode, true)?;
        let clipped_frame = frame(&clipped)?;
        assert!(colored_pixels(clipped_frame, Color::Red).is_empty());
        assert_eq!(colored_pixels(clipped_frame, Color::Blue), control_blue);
    }
    Ok(())
}

fn open_case(mode: &str, clipped: bool) -> Result<HtmlBrowserSession, String> {
    let clip = if clipped { ";clip-path:inset(50%)" } else { "" };
    let html = format!(
        "<!doctype html><html><head><style>html,body{{margin:0}}</style></head><body><div style='writing-mode:{mode};text-orientation:upright;width:160px;height:120px;font-size:20px;line-height:20px'><p style='margin:0{clip}'><span style='color:red'>隠</span></p><p style='margin:0'><span style='color:blue'>本文</span></p></div></body></html>"
    );
    let source = HtmlBrowserSource::new(&html, "https://example.test/vertical-inset.html")
        .map_err(|error| error.to_string())?;
    let viewport = HtmlBrowserViewport::new(VIEWPORT_WIDTH, VIEWPORT_HEIGHT, 1.0)
        .map_err(|error| error.to_string())?;
    HtmlBrowserSession::new(source, viewport).map_err(|error| error.to_string())
}

fn frame(session: &HtmlBrowserSession) -> Result<&crate::HtmlBrowserFrame, String> {
    session
        .latest_frame()
        .ok_or_else(|| "missing vertical inset frame".to_owned())
}

#[derive(Clone, Copy)]
enum Color {
    Red,
    Blue,
}

fn colored_pixels(frame: &crate::HtmlBrowserFrame, color: Color) -> Vec<(u32, u32)> {
    (0..frame.viewport.height)
        .flat_map(|y| (0..frame.viewport.width).map(move |x| (x, y)))
        .filter(|&(x, y)| {
            let index = (y as usize * frame.viewport.width as usize + x as usize) * CHANNEL_COUNT;
            let Some(pixel) = frame.pixels.get(index..index + CHANNEL_COUNT) else {
                return false;
            };
            match color {
                Color::Red => pixel[0] > pixel[2].saturating_add(10),
                Color::Blue => pixel[2] > pixel[0].saturating_add(10),
            }
        })
        .collect()
}
