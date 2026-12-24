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
    let (width, height) = image_box_size(src, available, style);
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
    image_geometry(source, available_width, style).size
}

pub(super) struct ImageGeometry {
    pub(super) size: (f32, f32),
    pub(super) has_natural_size: bool,
}

pub(super) fn image_geometry(
    source: &str,
    available_width: f32,
    style: &CssStyle,
) -> ImageGeometry {
    let dimensions = png::data_dimensions(source)
        .or_else(|| gif_dimensions(source))
        .or_else(|| encoded_dimensions(source));
    let natural = dimensions.unwrap_or((
        available_width,
        available_width.min(DEFAULT_IMAGE_MAX_HEIGHT),
    ));
    ImageGeometry {
        size: constrained_size(natural, available_width, style),
        has_natural_size: dimensions.is_some(),
    }
}

fn encoded_dimensions(source: &str) -> Option<(f32, f32)> {
    let (metadata, encoded) = source.split_once(',')?;
    let format = if metadata.eq_ignore_ascii_case("data:image/jpeg;base64") {
        image::ImageFormat::Jpeg
    } else if metadata.eq_ignore_ascii_case("data:image/webp;base64") {
        image::ImageFormat::WebP
    } else {
        return None;
    };
    // JPEG は寸法取得だけでも入力を終端まで読む。通常はヘッダーだけを渡し、大きな付加情報がある場合に限り読み足す。
    let mut end = encoded.len().min(4096);
    loop {
        let header = base64::engine::general_purpose::STANDARD
            .decode(&encoded.as_bytes()[..end])
            .ok()?;
        let reader = image::ImageReader::with_format(std::io::Cursor::new(header), format);
        if let Ok((width, height)) = reader.into_dimensions() {
            return (width > 0 && height > 0).then_some((width as f32, height as f32));
        }
        if end == encoded.len() {
            return None;
        }
        end = encoded.len().min(end.saturating_mul(4));
    }
}

fn constrained_size(natural: (f32, f32), available_width: f32, style: &CssStyle) -> (f32, f32) {
    let width = style.width.map(|value| value.resolve(available_width));
    let maximum_height = style.max_height.unwrap_or(f32::INFINITY);
    let maximum_width = style
        .max_width
        .map(|maximum| maximum.resolve(available_width))
        .unwrap_or(f32::INFINITY);
    // 自動寸法側の上限で、反対軸の指定寸法まで縮めない。
    let (width, height) = match (width, style.height) {
        (Some(w), Some(h)) => (w.min(maximum_width), h.min(maximum_height)),
        (Some(w), None) => {
            let used = w.min(maximum_width);
            (used, (natural.1 * used / natural.0).min(maximum_height))
        }
        (None, Some(h)) => {
            let used = h.min(maximum_height);
            ((natural.0 * used / natural.1).min(maximum_width), used)
        }
        (None, None) => {
            let mut size = natural;
            let limit = style.max_width.map_or_else(
                || (available_width - style.margin_left - style.margin_right).max(MIN_LAYOUT_WIDTH),
                |_| maximum_width,
            );
            scale_image_to_maximum(&mut size.0, &mut size.1, limit, maximum_height);
            size
        }
    };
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
