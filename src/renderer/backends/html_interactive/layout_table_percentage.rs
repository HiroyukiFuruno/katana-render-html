use super::{distribute_percentage_guess, resolve_flexible_widths, specified_width};

use crate::renderer::backends::html_interactive::constants::CSS_LAYOUT_SUBPIXEL_SCALE as UNITS;

// Blink はセルの開始位置を求める前に各列を LayoutUnit に変換する。
// 先に浮動小数のまま足すと、後続の文字が別のサブピクセルに描かれる。
pub(super) fn with_room(
    widths: &[Option<f32>],
    minimums: &[f32],
    available: f32,
) -> Option<Vec<f32>> {
    let total: f32 = widths.iter().flatten().sum();
    if total <= 0.0 {
        return None;
    }
    let declared = widths
        .iter()
        .map(|v| v.map(|w| (w * UNITS).floor() / UNITS))
        .collect::<Vec<_>>();
    let minimums = minimums
        .iter()
        .map(|w| (w * UNITS).ceil() / UNITS)
        .collect::<Vec<_>>();
    let preferred = super::preferred_widths(&declared, &minimums);
    let remainder = available - preferred.iter().sum::<f32>();
    if remainder < 0.0 {
        return None;
    }
    if declared.contains(&None) {
        let specified = specified_width(&declared, &minimums, available);
        return Some(resolve_flexible_widths(
            declared, minimums, available, specified,
        ));
    }
    let mut columns = preferred;
    let mut unassigned = remainder;
    for (width, ratio) in columns.iter_mut().zip(widths.iter().flatten()) {
        let delta = (remainder * UNITS * ratio / total).floor() / UNITS;
        *width += delta;
        unassigned -= delta;
    }
    *columns.last_mut()? += unassigned;
    Some(columns)
}

// 最小幅を割り込まないよう切り上げ、割合から得た幅と各列の取り分は切り捨てる。
// ブラウザーと同様に端数の合計を最後の割合指定列へ戻す。
pub(super) fn constrained(
    widths: &[Option<f32>],
    minimums: &[f32],
    available: f32,
) -> Option<Vec<f32>> {
    let target = (available * UNITS).floor();
    let minimums: Vec<_> = minimums.iter().map(|w| (w * UNITS).ceil()).collect();
    let declared: Vec<_> = widths
        .iter()
        .map(|w| w.map(|n| (n * UNITS).floor()))
        .collect();
    if minimums.iter().sum::<f32>() > target {
        return None;
    }
    let mut units = distribute_percentage_guess(&declared, &minimums, target);
    let mut remainder = target;
    for value in &mut units {
        *value = value.floor();
        remainder -= *value;
        *value /= UNITS;
    }
    *units.last_mut()? += remainder / UNITS;
    Some(units)
}

#[cfg(test)]
mod tests {
    use super::{constrained, with_room};

    #[test]
    fn a_percentage_table_returns_the_rounding_balance_to_the_last_column() {
        let widths = [22., 65., 13.].map(|ratio| Some(ratio * 587.0 / 100.0));
        let columns = with_room(&widths, &[36.765_625, 271.968_75, 76.25], 587.);
        assert_eq!(columns, Some(vec![129.125, 381.5625, 76.3125]));
    }

    #[test]
    fn auto_width_receives_the_space_left_by_each_rounded_column() {
        let columns = with_room(
            &[Some(33.18), Some(121.66), Some(99.54), None],
            &[44.171_875, 70., 55., 80.],
            553.,
        );
        assert_eq!(
            columns,
            Some(vec![44.171_875, 121.656_25, 99.531_25, 287.640_63])
        );
        assert!(with_room(&[Some(0.001)], &[0.0001], 0.001).is_none());
        assert!(with_room(&[None], &[1.], 10.).is_none());
    }

    #[test]
    fn percent_columns_match_chrome_and_return_the_remainder_to_the_last_column() {
        for (available, ratios, minimums, expected) in [
            (
                587.0,
                [22., 65., 13.],
                [36.765_625, 271.968_75, 76.375],
                [129.093_75, 381.515_63, 76.390_625],
            ),
            (
                500.0,
                [25., 55., 20.],
                [46.5, 101.593_75, 130.031_25],
                [115.640_625, 254.3125, 130.046_88],
            ),
            (
                399.0,
                [20., 40., 40.],
                [96.5, 56.593_75, 62.031_25],
                [96.5, 151.015_63, 151.484_38],
            ),
        ] {
            let widths = ratios.map(|r| Some(r * available / 100.0));
            assert_eq!(
                constrained(&widths, &minimums, available),
                Some(expected.to_vec())
            );
        }
        assert_eq!(
            constrained(&[Some(75.3), Some(175.7)], &[85.0, 10.0], 251.0),
            Some(vec![85.0, 166.0])
        );
    }

    #[test]
    fn no_space_for_rounded_minimums_preserves_the_subpixel_distribution() {
        assert!(constrained(&[Some(0.001)], &[0.0001], 0.001).is_none());
    }
}
