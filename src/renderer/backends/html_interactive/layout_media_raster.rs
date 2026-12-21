use super::super::style::CssStyle;
use super::{DEFAULT_IMAGE_MAX_HEIGHT, MIN_LAYOUT_WIDTH, attribute, png};
use base64::Engine as _;

pub(in super::super) fn inline_image_dimensions(
    attributes: &[(String, String)],
    style: &CssStyle,
    available: f32,
) -> Option<(f32, f32)> {
    let src = attribute(attributes, "src")?;
    let margins = style.margin_left + style.margin_right;
    let (width, height) = image_box_size(src, (available - margins).max(MIN_LAYOUT_WIDTH), style);
    Some((
        (width + margins).max(MIN_LAYOUT_WIDTH),
        height + style.margin_top + style.margin_bottom,
    ))
}

fn gif_dimensions(source: &str) -> Option<(f32, f32)> {
    let (metadata, encoded) = source.split_once(',')?;
    if !metadata.eq_ignore_ascii_case("data:image/gif;base64") {
        return None;
    }
    // 論理スクリーンの寸法は先頭10バイトにある。画素やフレームは展開しない。
    let header = base64::engine::general_purpose::STANDARD
        .decode(encoded.get(..16)?)
        .ok()?;
    if !matches!(header.get(..6)?, b"GIF87a" | b"GIF89a") {
        return None;
    }
    let width = u16::from_le_bytes(header.get(6..8)?.try_into().ok()?);
    let height = u16::from_le_bytes(header.get(8..10)?.try_into().ok()?);
    (width > 0 && height > 0).then_some((f32::from(width), f32::from(height)))
}

pub(super) fn image_box_size(source: &str, available_width: f32, style: &CssStyle) -> (f32, f32) {
    let natural = png::data_dimensions(source)
        .or_else(|| gif_dimensions(source))
        .unwrap_or((
            available_width,
            available_width.min(DEFAULT_IMAGE_MAX_HEIGHT),
        ));
    let mut width = style
        .width
        .map(|width| width.resolve(available_width))
        .unwrap_or(natural.0);
    let mut height = style
        .height
        .unwrap_or_else(|| natural.1 * width / natural.0);
    let maximum_width = style
        .max_width
        .map(|maximum| maximum.resolve(available_width))
        .unwrap_or_else(|| {
            if style.width.is_some() {
                f32::INFINITY
            } else {
                available_width
            }
        });
    scale_image_to_maximum(&mut width, &mut height, maximum_width, f32::INFINITY);
    if let Some(maximum_height) = style.max_height {
        scale_image_to_maximum(&mut width, &mut height, f32::INFINITY, maximum_height);
    }
    (width.max(MIN_LAYOUT_WIDTH), height.max(MIN_LAYOUT_WIDTH))
}

fn scale_image_to_maximum(
    width: &mut f32,
    height: &mut f32,
    maximum_width: f32,
    maximum_height: f32,
) {
    let scale = (maximum_width / *width)
        .min(maximum_height / *height)
        .min(1.0);
    *width *= scale;
    *height *= scale;
}

#[cfg(test)]
#[path = "layout_media_raster_tests.rs"]
mod tests;
