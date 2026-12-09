use skia_safe::{
    AlphaType, BlendMode, Color, ColorType, ImageInfo, M44, Matrix, Paint, PaintStyle, PathBuilder,
    Point, surfaces,
};
use tiny_skia::Pixmap;

const FRACTIONAL_SIZE: u32 = 48;
const FRACTIONAL_BACKDROP: [u8; 4] = [30, 30, 30, 255];
const AA_RECT_ORIGIN: f32 = 4.296875;
const AA_RECT_EXTENT: f32 = 32.0;

#[test]
fn fractional_generated_clip_preserves_uniform_backdrop() -> Result<(), String> {
    let clipped = render_html_frame(
        r##"<svg xmlns="http://www.w3.org/2000/svg" width="48" height="48"><defs><clipPath id="clip"><rect x="4.296875" y="4.296875" width="32" height="32"/></clipPath></defs><g clip-path="url(#clip)"><rect width="48" height="48" fill="#1e1e1e"/></g></svg>"##,
    )?;
    let background_only =
        render_html_frame(r##"<svg xmlns="http://www.w3.org/2000/svg" width="48" height="48"/>"##)?;
    for (case, pixels) in [
        ("fractional clip", clipped),
        ("background only", background_only),
    ] {
        if let Some((index, pixel)) = pixels
            .as_chunks::<4>()
            .0
            .iter()
            .enumerate()
            .find(|(_, pixel)| **pixel != FRACTIONAL_BACKDROP)
        {
            let x = index as u32 % FRACTIONAL_SIZE;
            let y = index as u32 / FRACTIONAL_SIZE;
            return Err(format!(
                "{case} changed uniform fractional backdrop at ({x}, {y}): expected {FRACTIONAL_BACKDROP:?}, actual [{}, {}, {}, {}]",
                pixel[0], pixel[1], pixel[2], pixel[3]
            ));
        }
    }
    Ok(())
}

#[test]
fn fractional_aa_only_matches_independent_skia_src_over_control() -> Result<(), String> {
    let svg = fractional_aa_only_svg();
    let actual = render_html_frame(&svg)?;
    let expected = render_src_over_control()?;
    assert_eq!(actual.as_slice(), expected.data());
    Ok(())
}

fn render_html_frame(svg: &str) -> Result<Vec<u8>, String> {
    let html = format!(
        "<style>html,body{{margin:0;width:48px;height:48px;background:#1e1e1e}}svg{{display:block}}</style>{svg}"
    );
    let source = super::HtmlBrowserSource::new(html, "https://example.test/clip-identity.html")
        .map_err(|error| error.to_string())?;
    let viewport = super::HtmlBrowserViewport::new(FRACTIONAL_SIZE, FRACTIONAL_SIZE, 1.0)
        .map_err(|error| error.to_string())?;
    let session =
        super::HtmlBrowserSession::new(source, viewport).map_err(|error| error.to_string())?;
    session
        .latest_frame()
        .map(|frame| frame.pixels.clone())
        .ok_or_else(|| "fractional clip frame missing".to_owned())
}

fn fractional_aa_only_svg() -> String {
    format!(
        r##"<svg xmlns="http://www.w3.org/2000/svg" width="{FRACTIONAL_SIZE}" height="{FRACTIONAL_SIZE}"><rect x="{AA_RECT_ORIGIN}" y="{AA_RECT_ORIGIN}" width="{AA_RECT_EXTENT}" height="{AA_RECT_EXTENT}" fill="#1e1e1e"/></svg>"##
    )
}

fn render_src_over_control() -> Result<Pixmap, String> {
    let mut pixmap = uniform_backdrop()?;
    let path = fractional_rect_path();
    let paint = src_over_fill_paint();
    let dimensions = (FRACTIONAL_SIZE as i32, FRACTIONAL_SIZE as i32);
    let info = ImageInfo::new(dimensions, ColorType::RGBA8888, AlphaType::Premul, None);
    let identity = Matrix::new_identity();
    {
        let mut surface =
            surfaces::wrap_pixels(&info, pixmap.data_mut(), info.min_row_bytes(), None)
                .ok_or_else(|| "Skia AA control surface creation failed".to_owned())?;
        surface.canvas().set_matrix(&M44::from(&identity));
        surface.canvas().draw_path(&path, &paint);
    }
    Ok(pixmap)
}

fn fractional_rect_path() -> skia_safe::Path {
    let end = AA_RECT_ORIGIN + AA_RECT_EXTENT;
    let mut builder = PathBuilder::new();
    builder
        .move_to(Point::new(AA_RECT_ORIGIN, AA_RECT_ORIGIN))
        .line_to(Point::new(end, AA_RECT_ORIGIN))
        .line_to(Point::new(end, end))
        .line_to(Point::new(AA_RECT_ORIGIN, end))
        .close();
    builder.detach()
}

fn src_over_fill_paint() -> Paint {
    let mut paint = Paint::default();
    paint
        .set_color(Color::from_rgb(
            FRACTIONAL_BACKDROP[0],
            FRACTIONAL_BACKDROP[1],
            FRACTIONAL_BACKDROP[2],
        ))
        .set_style(PaintStyle::Fill)
        .set_anti_alias(true)
        .set_blend_mode(BlendMode::SrcOver);
    paint
}

fn uniform_backdrop() -> Result<Pixmap, String> {
    let Some(mut pixmap) = Pixmap::new(FRACTIONAL_SIZE, FRACTIONAL_SIZE) else {
        return Err("Skia AA control backdrop allocation failed".to_owned());
    };
    for pixel in pixmap
        .data_mut()
        .as_chunks_mut::<{ FRACTIONAL_BACKDROP.len() }>()
        .0
    {
        pixel.copy_from_slice(&FRACTIONAL_BACKDROP);
    }
    Ok(pixmap)
}
