use super::{UniformBorderGeometry, escape_xml};

// 奇数幅ではブラウザーが測る経路とSVGの線の中心が半画素離れる。
// 角を曲がるたびに生じる差を次の直線へ持ち越さないよう、各辺の開始位置を指定する。
pub(super) fn append(
    svg: &mut String,
    origin: (f32, f32),
    geometry: &UniformBorderGeometry<'_>,
    dash: &str,
    length: f32,
) {
    let left = origin.0 + geometry.origin_inset;
    let top = origin.1 + geometry.origin_inset;
    let w = geometry.painted_width;
    let h = geometry.painted_height;
    let right = left + w;
    let bottom = top + h;
    let a = geometry.radius.0.min(w * 0.5);
    let b = geometry.radius.1.min(h * 0.5);
    let across = w - 2.0 * a;
    let down = h - 2.0 * b;
    let half = length / 2.0;
    let side = across + (half - across - down) / 2.0;
    let color = escape_xml(geometry.border);
    let width = geometry.border_width;
    svg.push_str(&format!(
        r#"<g fill="none" stroke="{color}" stroke-width="{width}"{dash}>"#
    ));
    for (offset, x, y, dx, dy, tx, ty) in [
        (0.0, left + a, top, across, 0.0, right, top + b),
        (side, right, top + b, 0.0, down, right - a, bottom),
        (half, right - a, bottom, -across, 0.0, left, bottom - b),
        (half + side, left, bottom - b, 0.0, -down, left + a, top),
    ] {
        svg.push_str(&format!(
            r#"<path stroke-dashoffset="{offset}" d="M{x} {y} l{dx} {dy} A{a} {b} 0 0 1 {tx} {ty}"/>"#
        ));
    }
    svg.push_str("</g>");
}

#[cfg(test)]
mod tests {
    use super::super::{CssStyle, append_uniform_border};

    #[test]
    fn odd_rounded_dashes_keep_the_opposite_side_on_the_measured_path() {
        let style = CssStyle::from_attributes(
            &[(
                "style".to_string(),
                "border: 1px dashed red; border-radius: 6px".to_string(),
            )],
            &CssStyle::browser_default(),
        );
        let mut svg = String::new();
        append_uniform_border(&mut svg, 0.0, 0.0, 554.0, 56.0, &style);
        let markup = format!(
            r#"<svg xmlns="http://www.w3.org/2000/svg" width="554" height="56">{svg}</svg>"#
        );
        let tree = resvg::usvg::Tree::from_str(&markup, &resvg::usvg::Options::default());
        assert!(tree.is_ok());
        assert_eq!(svg.matches("stroke-dashoffset").count(), 4);
        assert!(svg.contains(r#"stroke-dashoffset="604.3"#));
        assert!(svg.contains(r#"M548 55.5 l-542 0"#));
    }
}
