import unittest

from html_performance_independent_stats import evaluate_independent_regression


class IndependentRegressionTest(unittest.TestCase):
    def test_detects_a_clear_shift_in_the_regression_direction(self) -> None:
        old = list(range(25))
        new = list(range(100, 125))
        self.assertTrue(evaluate_independent_regression(old, new).detected_bad)
        self.assertFalse(evaluate_independent_regression(new, old).detected_bad)

    def test_uses_distributions_instead_of_trial_positions(self) -> None:
        first = [1.0] * 15 + [3.0] * 10
        second = [2.0] * 10 + [3.0] * 15
        self.assertEqual(evaluate_independent_regression(first, second),
                         evaluate_independent_regression(first[::-1], second[::-1]))

    def test_preserves_family_error_rate_with_equal_samples(self) -> None:
        result = evaluate_independent_regression([5.0] * 25, [5.0] * 25)
        self.assertEqual(result.comparison_alpha, 0.05 / 1008)
        self.assertEqual(result.p_value, 1.0)
        self.assertFalse(result.detected_bad)

    def test_rejects_missing_or_invalid_measurements(self) -> None:
        for invalid in ([1.0] * 24, [1.0] * 24 + [float("nan")], [1.0] * 24 + [-1.0]):
            with self.subTest(invalid=invalid), self.assertRaises(ValueError):
                evaluate_independent_regression([1.0] * 25, invalid)
