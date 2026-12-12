"""One-sided comparisons of independently measured HTML performance samples."""

from __future__ import annotations

from collections.abc import Sequence
import importlib.metadata
import math

from html_performance_paired_stats import DEFAULT_FAMILY_COMPARISONS, EXPECTED_SAMPLE_COUNT, RegressionResult


def _samples(values: Sequence[float], label: str) -> tuple[float, ...]:
    if len(values) != EXPECTED_SAMPLE_COUNT:
        raise ValueError(f"{label} must contain exactly {EXPECTED_SAMPLE_COUNT} samples")
    if any(isinstance(value, bool) or not math.isfinite(value) or value < 0 for value in values):
        raise ValueError(f"{label} must contain finite nonnegative measurements")
    return tuple(float(value) for value in values)


def evaluate_independent_regression(baseline: Sequence[float],
                                    candidate: Sequence[float]) -> RegressionResult:
    """Test for higher candidate values without pairing unrelated trial indices."""
    baseline_values = _samples(baseline, "baseline")
    candidate_values = _samples(candidate, "candidate")
    version = importlib.metadata.version("scipy")
    if version != "1.18.1":
        raise RuntimeError(f"unsupported SciPy version: {version}")
    from scipy.stats import mannwhitneyu

    result = mannwhitneyu(candidate_values, baseline_values,
                          alternative="greater", method="asymptotic", use_continuity=True)
    p_value, statistic = float(result.pvalue), float(result.statistic)
    if not math.isfinite(p_value) or not 0 <= p_value <= 1 or not math.isfinite(statistic):
        raise ValueError("SciPy returned an invalid independent regression result")
    alpha = 0.05 / DEFAULT_FAMILY_COMPARISONS
    return RegressionResult(
        library="scipy==1.18.1 scipy.stats.mannwhitneyu",
        method="mannwhitneyu(greater, asymptotic, tie correction, continuity correction)",
        sample_count=EXPECTED_SAMPLE_COUNT,
        comparison_alpha=alpha,
        test_performed=True,
        p_value=p_value,
        statistic=statistic,
        detected_bad=p_value <= alpha,
        reason=None,
    )
