// 半径をそのまま円周に換算すると、角の分割精度の差で破線の本数が変わる。
// ブラウザーと同じく、1/4楕円を有理2次曲線として半画素以内の弦で測る。
struct Corner {
    a: f32,
    b: f32,
}
impl Corner {
    fn position(&self, t: f32) -> (f32, f32) {
        let s = 1.0 - t;
        let mixed = std::f32::consts::SQRT_2 * s * t;
        let weight = s * s + mixed + t * t;
        (
            self.a * (s * s + mixed) / weight,
            self.b * (t * t + mixed) / weight,
        )
    }

    fn length(&self, start: f32, end: f32, depth: u8) -> f32 {
        let (x, y) = self.position(start);
        let (u, v) = self.position(end);
        let half = (start + end) * 0.5;
        let (mx, my) = self.position(half);
        let error = (mx - (x + u) * 0.5).abs().max((my - (y + v) * 0.5).abs());
        if error <= 0.5 || depth >= 10 {
            return (u - x).hypot(v - y);
        }
        self.length(start, half, depth + 1) + self.length(half, end, depth + 1)
    }
}

pub(super) fn perimeter(width: f32, height: f32, radius: (f32, f32), thickness: f32) -> f32 {
    // 奇数幅の中心は、外側へ整数画素に揃えた経路を用いる。
    let outset = (thickness * 0.5).fract();
    let w = width + 2.0 * outset;
    let h = height + 2.0 * outset;
    if radius.0 <= 0.0 || radius.1 <= 0.0 {
        return 2.0 * (w + h);
    }
    let a = (radius.0 + outset).min(w / 2.0);
    let b = (radius.1 + outset).min(h / 2.0);
    let corner = Corner { a, b };
    let straight = 2.0 * (w + h) - 4.0 * (a + b);
    straight + 4.0 * corner.length(0.0, 1.0, 0)
}

#[cfg(test)]
mod tests {
    use super::perimeter;

    #[test]
    fn rounded_dash_period_matches_browser_across_corner_sizes() {
        for (radius, length) in [
            (2.0, 1215.0),
            (3.0, 1214.0),
            (4.0, 1212.0),
            (5.0, 1210.0),
            (6.0, 1208.0),
            (7.0, 1207.0),
            (8.0, 1205.0),
            (9.0, 1204.0),
            (10.0, 1202.0),
            (11.0, 1200.0),
            (12.0, 1198.0),
            (13.0, 1197.0),
            (14.0, 1195.0),
            (15.0, 1193.0),
            (16.0, 1191.0),
            (18.0, 1188.0),
            (21.0, 1183.0),
            (24.0, 1177.0),
        ] {
            assert_eq!(
                perimeter(553.0, 55.0, (radius - 0.5, radius - 0.5), 1.0).floor(),
                length
            );
        }
        assert_eq!(perimeter(552.0, 54.0, (11.0, 11.0), 2.0).floor(), 1192.0);
    }
}
