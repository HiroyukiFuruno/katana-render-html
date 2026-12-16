"""Apply the RSS limits to a frozen reference and an independently sampled candidate."""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import asdict, dataclass

import html_performance_memory_evidence as evidence
import html_performance_memory_policy as memory
import verify_html_performance_evidence as gate


POLICY_VERSION = "html-memory-v7-fixed-reference-v1"


@dataclass(frozen=True)
class FrozenMeasurements:
    phases: dict[str, tuple[tuple[float, float], ...]]
    no_scroll: bool
    full_y_matches_redisplay_rss: bool

    def phase_values(self, phase: str, *, no_scroll: bool) -> tuple[list[float], list[float]]:
        elapsed, peaks = zip(*self.phases[phase], strict=True)
        return [0.0] * len(elapsed) if no_scroll else list(elapsed), list(peaks)


def _increments(peak: list[float], cold: list[float], previous: list[float]) -> list[float]:
    gate.require(all(current >= prior for current, prior in zip(peak, previous, strict=True)),
                 "cumulative peak RSS decreases after cold open")
    return [current - initial for current, initial in zip(peak, cold, strict=True)]


def _inherit_cold(phase_result: gate.JsonObject, cold: gate.JsonObject,
                  base_increments: list[float], candidate_increments: list[float],
                  base_peaks: list[float]) -> None:
    permitted = sorted(increment + min(memory.SMALL_PEAK_BYTES, peak * memory.SMALL_PEAK_RATIO)
                       for increment, peak in zip(base_increments, base_peaks, strict=True))
    excess = max(actual - limit for actual, limit in zip(sorted(candidate_increments), permitted, strict=True))
    bounds = (gate._object(phase_result[key], "peak delta") for key in ("median", "p95", "maximum"))
    bounded = all(gate._numeric(delta["delta_bytes"], "peak RSS delta") <= memory.MAX_PEAK_BYTES
                  and gate._numeric(delta["delta_ratio"], "peak RSS ratio") <= memory.MAX_PEAK_RATIO
                  for delta in bounds)
    regression = gate._object(phase_result["time_regression"], "time regression")
    if cold["peak_allowed"] is True and bounded and excess <= 0 and regression["detected_bad"] is False:
        phase_result["peak_allowed"] = True
        phase_result["category"] = "bounded-inherited-cold"
        phase_result["max_quantile_increment_excess_bytes"] = excess


def evaluate_fixed_memory(baseline: FrozenMeasurements, candidate: list[gate.JsonObject],
                          retained_rss: Sequence[float]) -> gate.JsonObject:
    """Compare authenticated samples while retaining per-run cumulative RSS checks."""
    gate.require(set(baseline.phases) == set(gate.PHASES)
                 and all(len(rows) == memory.SAMPLE_COUNT for rows in baseline.phases.values())
                 and len(candidate) == memory.SAMPLE_COUNT,
                 "25 baseline and candidate observations are required")
    version = memory.INCREMENTAL_RSS_POLICY_VERSION
    no_scroll = baseline.no_scroll and evidence._proven_no_scroll(candidate)
    _, base_cold = baseline.phase_values("cold_open", no_scroll=False)
    _, candidate_cold = evidence._phase_values(candidate, "cold_open", no_scroll=False)
    base_previous, candidate_previous = base_cold, candidate_cold
    phases: dict[str, gate.JsonObject] = {}
    below_time_limit = True
    for phase in gate.PHASES:
        no_scroll_phase = no_scroll and phase == "full_y"
        base_elapsed, base_rss = baseline.phase_values(phase, no_scroll=no_scroll_phase)
        candidate_elapsed, candidate_rss = evidence._phase_values(candidate, phase, no_scroll=no_scroll_phase)
        below_time_limit = below_time_limit and max(candidate_elapsed) < 3000.0
        phases[phase] = asdict(memory.evaluate_peak_phase(base_rss, candidate_rss, base_elapsed, candidate_elapsed,
                                                          policy_version=version, fixed_reference=True))
        if phase == "cold_open":
            continue
        _, base_peaks = baseline.phase_values(phase, no_scroll=False)
        _, candidate_peaks = evidence._phase_values(candidate, phase, no_scroll=False)
        _inherit_cold(phases[phase], phases["cold_open"], _increments(base_peaks, base_cold, base_previous),
                      _increments(candidate_peaks, candidate_cold, candidate_previous), base_peaks)
        base_previous, candidate_previous = base_peaks, candidate_peaks
    if (no_scroll and baseline.full_y_matches_redisplay_rss
            and evidence._full_y_rss_matches_re_display(candidate)):
        phases["full_y"]["peak_allowed"] = phases["re_display"]["peak_allowed"]
        phases["full_y"]["category"] = "inherited-re-display"
        phases["full_y"]["inheritedCategory"] = phases["re_display"]["category"]
    retention = memory.evaluate_retention(retained_rss, policy_version=version)
    return {"version": POLICY_VERSION, "comparisonStatus": "fixedReference", "phases": phases,
            "retention": asdict(retention),
            "allCandidatePhasesUnderThreeSeconds": below_time_limit,
            "policyPass": below_time_limit and retention.retention_allowed
                          and all(phase["peak_allowed"] is True for phase in phases.values())}
