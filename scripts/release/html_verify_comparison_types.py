from __future__ import annotations

from typing import TypedDict


class Percentiles(TypedDict):
    median: float
    p95: float


class RssPercentiles(Percentiles):
    max: float


class PhaseAggregate(TypedDict):
    sample_count: int
    elapsed_ms: Percentiles
    peak_rss_bytes: RssPercentiles


class ArmAggregate(TypedDict):
    arm: str | None
    viewport: object
    sample_count: int
    phases: dict[str, PhaseAggregate]


class ComparisonAggregate(TypedDict):
    measurement_executed: bool
    acceptance: bool
    reason: str
    viewport: object
    arms: dict[str, ArmAggregate]
    comparison: dict[str, dict[str, float]]
