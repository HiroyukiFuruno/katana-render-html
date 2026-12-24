use super::distribute_percentage_guess;

#[test]
fn percentage_guess_distributes_space_above_minimums() {
    let widths = distribute_percentage_guess(
        &[Some(100.0), Some(200.0), Some(100.0)],
        &[30.0, 50.0, 80.0],
        200.0,
    );
    assert!((widths.iter().sum::<f32>() - 200.0).abs() < 0.01);
    assert!(
        widths
            .iter()
            .zip([30.0, 50.0, 80.0])
            .all(|(actual, minimum)| *actual >= minimum)
    );
    assert_eq!(widths, [41.666668, 75.0, 83.333336]);
    assert!(widths[1] > widths[0]);
}

#[test]
fn grid_distribution_uses_max_content_ratio_for_undeclared_columns() {
    let widths = super::grid_widths::resolve_grid_flexible_widths(
        vec![None, Some(154.0), None],
        vec![43.46875, 53.09375, 40.78125],
        vec![70.328125, 154.0, 237.046_88],
        570.0,
    );
    assert!((widths[0] - 95.171875).abs() < 0.01);
    assert!((widths[1] - 154.0).abs() < 0.01);
    assert!((widths[2] - 320.828_13).abs() < 0.01);
}

#[test]
fn empty_spanned_grid_columns_share_available_width() {
    let widths = super::grid_widths::resolve_grid_flexible_widths(
        vec![None, None],
        vec![0.0, 0.0],
        vec![0.0, 0.0],
        200.0,
    );
    assert_eq!(widths, [100.0, 100.0]);
}

#[test]
fn percentage_guess_clamps_declared_width_below_minimum() {
    let widths = distribute_percentage_guess(&[Some(100.0), Some(20.0)], &[30.0, 40.0], 100.0);
    assert_eq!(widths, [60.0, 40.0]);
}

#[test]
fn percentage_guess_handles_zero_weight_and_minimum_only_columns() {
    let widths = distribute_percentage_guess(&[None, Some(20.0)], &[0.0, 20.0], 50.0);
    assert_eq!(widths, [0.0, 20.0]);
    let widths = distribute_percentage_guess(&[None, None], &[0.0, 0.0], 50.0);
    assert_eq!(widths, [0.0, 0.0]);
}
