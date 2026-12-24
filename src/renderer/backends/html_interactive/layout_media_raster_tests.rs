use super::{CssStyle, gif_dimensions, inline_image_dimensions};
use base64::Engine as _;

#[test]
fn gif_canvas_uses_little_endian_dimensions_and_rejects_invalid_headers() {
    let encode = |header: &[u8]| {
        format!(
            "data:image/gif;base64,{}",
            base64::engine::general_purpose::STANDARD.encode(header)
        )
    };
    for signature in [b"GIF87a", b"GIF89a"] {
        let header = [signature.as_slice(), &[7, 1, 5, 2, 0, 0]].concat();
        assert_eq!(gif_dimensions(&encode(&header)), Some((263.0, 517.0)));
    }
    for invalid in [
        b"GIF".as_slice(),
        b"BAD89a\x01\0\x01\0\0\0",
        b"GIF89a\0\0\x01\0\0\0",
    ] {
        assert_eq!(gif_dimensions(&encode(invalid)), None);
    }
    assert_eq!(
        gif_dimensions("data:image/gif;base64,!!!!!!!!!!!!@@@@"),
        None
    );
}

#[test]
fn inline_gif_uses_natural_size_and_css_constraints_in_the_containing_line() {
    let src = (
        "src".into(),
        "data:image/gif;base64,R0lGODlhAQABAIAAAAAAAP///ywAAAAAAQABAAACAUwAOw==".into(),
    );
    let style = CssStyle::browser_default();
    assert_eq!(
        inline_image_dimensions(std::slice::from_ref(&src), &style, 620.0),
        Some((1.0, 1.0))
    );
    let resized = CssStyle::from_element(
        "img",
        &[(
            "style".into(),
            "width:50%;max-height:40px;margin:2px 4px".into(),
        )],
        &style,
    );
    assert_eq!(
        inline_image_dimensions(&[src], &resized, 120.0),
        Some((68.0, 44.0))
    );
    assert_eq!(inline_image_dimensions(&[], &resized, 120.0), None);
}

#[test]
fn jpeg_and_webp_dimensions_drive_both_auto_axes() -> Result<(), image::ImageError> {
    for (format, label) in [
        (image::ImageFormat::Jpeg, "JPEG"),
        (image::ImageFormat::WebP, "webp"),
    ] {
        let mut bytes = std::io::Cursor::new(Vec::new());
        image::DynamicImage::new_rgb8(200, 100).write_to(&mut bytes, format)?;
        let data = bytes.into_inner();
        assert_dimensions(label, &data);
        if format == image::ImageFormat::Jpeg {
            let mut with_metadata = data[..2].to_vec();
            with_metadata.extend([0xff, 0xfe, 0x10, 0x02]);
            with_metadata.extend([0u8; 4096]);
            with_metadata.extend(&data[2..]);
            assert_dimensions(label, &with_metadata);
        }
    }
    Ok(())
}

fn assert_dimensions(label: &str, data: &[u8]) {
    let payload = base64::engine::general_purpose::STANDARD.encode(data);
    let source = format!("data:image/{label};base64,{payload}");
    for (css, expected) in [
        ("", (200.0, 100.0)),
        ("width:50%", (100.0, 50.0)),
        ("height:50px", (100.0, 50.0)),
        ("width:100px;height:40px", (100.0, 40.0)),
    ] {
        let style = CssStyle::from_element(
            "img",
            &[("style".into(), css.into())],
            &CssStyle::browser_default(),
        );
        let geometry = super::image_geometry(&source, 200.0, &style);
        assert!(geometry.has_natural_size, "{label} {css}");
        assert_eq!(geometry.size, expected, "{label} {css}");
    }
}

#[test]
fn invalid_or_unknown_image_keeps_an_explicitly_provisional_size() {
    for source in [
        "data:image/jpeg;base64,AAAA",
        "data:image/webp;base64,!!!!",
        "unknown",
    ] {
        let geometry = super::image_geometry(source, 200.0, &CssStyle::browser_default());
        assert!(!geometry.has_natural_size);
        assert_eq!(geometry.size, (200.0, 200.0));
    }
}
