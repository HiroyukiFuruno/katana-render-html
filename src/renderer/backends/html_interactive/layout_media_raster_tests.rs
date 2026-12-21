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
        Some((48.0, 44.0))
    );
    assert_eq!(inline_image_dimensions(&[], &resized, 120.0), None);
}
