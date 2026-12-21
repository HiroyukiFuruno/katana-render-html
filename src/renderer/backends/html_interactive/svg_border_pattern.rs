use super::super::super::style::CssBorderStyle;

#[path = "svg_border_perimeter.rs"]
mod geometry;

#[derive(Clone, Copy)]
pub(super) enum StrokePath {
    Edge(f32),
    Rect {
        width: f32,
        height: f32,
        radius: (f32, f32),
    },
}

impl StrokePath {
    pub(super) fn length(self, thickness: f32) -> f32 {
        match self {
            Self::Edge(length) => length,
            Self::Rect {
                width,
                height,
                radius,
            } => geometry::perimeter(width, height, radius, thickness),
        }
    }

    fn pattern(self, thickness: f32) -> Option<(f32, f32)> {
        let length = match self {
            Self::Edge(length) => length,
            Self::Rect { .. } => self.length(thickness).floor(),
        };
        let (dash, gap) = if thickness >= 3.0 {
            (2.0 * thickness, thickness)
        } else {
            (3.0 * thickness, 2.0 * thickness)
        };
        if thickness <= 0.0 || length <= 2.0 * dash {
            return None;
        }
        // 開いた辺は両端を線で終え、閉じた枠では最後にも隙間を残す。
        let open = matches!(self, Self::Edge(_));
        let minimum = 2.0 * dash + if open { gap } else { 2.0 * gap };
        if length <= minimum {
            let ratio = length / minimum;
            return Some((dash * ratio, gap * ratio));
        }
        let rest = if open { length - dash } else { length };
        let cycles = (rest / (dash + gap)).floor();
        let longer = rest / cycles - dash;
        let shorter = rest / (cycles + 1.0) - dash;
        let fitted = if shorter > 0.0 && (gap - shorter).abs() < (longer - gap).abs() {
            shorter
        } else {
            longer
        };
        Some((dash, fitted))
    }

    pub(super) fn attribute(self, style: CssBorderStyle, thickness: f32) -> String {
        match style {
            CssBorderStyle::Dashed => self.pattern(thickness).map_or_else(String::new, |(d, g)| {
                format!(r#" stroke-dasharray="{d} {g}""#)
            }),
            CssBorderStyle::Dotted => {
                format!(r#" stroke-dasharray="{thickness} {thickness}" stroke-linecap="round""#)
            }
            CssBorderStyle::None | CssBorderStyle::Solid => String::new(),
        }
    }
}

#[cfg(test)]
mod tests {
    use super::StrokePath;

    #[test]
    fn fitted_gaps_preserve_the_chrome_dash_count_and_both_endpoints() {
        for (length, thickness, count, ink) in [
            (7.0, 1.0, 2.0, 5.25),
            (8.0, 1.0, 2.0, 6.0),
            (41.0, 1.0, 9.0, 27.0),
            (43.0, 1.0, 9.0, 27.0),
            (120.0, 1.0, 24.0, 72.0),
            (556.0, 1.0, 112.0, 336.0),
            (120.0, 2.0, 12.0, 72.0),
            (166.0, 3.0, 19.0, 114.0),
            (191.0, 4.0, 16.0, 128.0),
            (316.0, 2.0, 32.0, 192.0),
        ] {
            let (dash, gap) = StrokePath::Edge(length)
                .pattern(thickness)
                .expect("known edge lengths must produce a dash pattern");
            assert!((dash * count - ink).abs() < 0.001);
            assert!((ink + gap * (count - 1.0) - length).abs() < 0.001);
        }
        assert_eq!(StrokePath::Edge(6.0).pattern(1.0), None);
    }

    #[test]
    fn rounded_path_uses_four_arcs_and_a_closing_gap() {
        let path = StrokePath::Rect {
            width: 118.0,
            height: 46.0,
            radius: (11.0, 11.0),
        };
        let (dash, gap) = path
            .pattern(2.0)
            .expect("known rounded path must produce a dash pattern");
        let perimeter = 308.0;
        assert_eq!(dash, 6.0);
        assert!(((dash + gap) * 31.0 - perimeter).abs() < 0.001);
    }
}
