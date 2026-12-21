from __future__ import annotations

import re
from collections.abc import Mapping
from pathlib import Path
from typing import cast

from html_performance_paired_stats import evaluate_paired_regression
from html_verify_aggregate import _aggregate_grouped_reports, _group_reports
from html_verify_bundle import Bundle
from html_verify_fields import JsonObject
from html_verify_guard import sha256
from html_verify_json_fields import _object, _objects, _text
from html_verify_policy import PHASES
from html_verify_report import _phase_sample


def evaluate_measurement_policy(
    report_paths: list[Path], expected: Mapping[str, object]
) -> JsonObject:
    """raw reportからHTML性能のcanonical paired policyを再計算する。"""
    expected_object = cast(JsonObject, expected)
    grouped = _group_reports(report_paths, expected_object)
    aggregate = _aggregate_grouped_reports(grouped, expected_object)
    tests: dict[str, dict[str, JsonObject]] = {}
    for phase in PHASES:
        tests[phase] = {}
        for metric in ("elapsed_ms", "peak_rss_bytes"):
            baseline = [
                _phase_sample(sample, phase)[0 if metric == "elapsed_ms" else 1]
                for pair in range(5)
                for sample in _objects(grouped["baseline"][pair]["samples"], "baseline samples")
            ]
            candidate = [
                _phase_sample(sample, phase)[0 if metric == "elapsed_ms" else 1]
                for pair in range(5)
                for sample in _objects(grouped["candidate"][pair]["samples"], "candidate samples")
            ]
            tests[phase][metric] = evaluate_paired_regression(baseline, candidate).to_json()
    return {
        "version": "paired-wilcoxon-family-v1",
        "familyComparisons": 84 * 6 * 2,
        "familyAlpha": 0.05,
        "comparisonAlpha": 0.05 / (84 * 6 * 2),
        "tests": tests,
        "policyPass": all(
            test["detectedBad"] is False
            for phase in tests.values()
            for test in phase.values()
        ),
        "aggregate": aggregate,
        "nullDifference": 0,
        "quietLoadLimit": 0.25,
        "phaseRecords": len(PHASES) * 50,
    }



def _issue_126_initial_rss_exception(
    bundle: Bundle, root: Path, expected: JsonObject, paths: list[Path],
    canonical: JsonObject, retained: list[float], requested: str,
) -> bool:
    """認証済みv7評価のうち、固定releaseの初回RSSだけをpolicyへ委譲する。"""
    if requested != "html-memory-v7":
        return False
    manifest_sha256 = sha256(bundle.directory / "bundle.json")
    try:
        cargo = (root / "Cargo.toml").read_text(encoding="utf8")
    except OSError:
        return False
    versions = re.findall(r'^\[workspace\.package\]\nversion = "([0-9]+\.[0-9]+\.[0-9]+)"$',
                          cargo, flags=re.MULTILINE)
    if len(versions) != 1:
        return False
    from html_performance_release_exception import (
        ISSUE_NUMBER,
        allows_issue_126_initial_rss,
        post_cold_increment_projection,
    )
    condition = _object(expected.get("catalogCondition"), "memory catalog condition")
    return allows_issue_126_initial_rss(
        release_version=versions[0], issue_number=ISSUE_NUMBER,
        candidate_head=_text(bundle.manifest.get("head"), "measured HEAD"),
        bundle_manifest_sha256=manifest_sha256,
        condition_id=_text(condition.get("condition_id"), "memory condition ID"),
        policy_version=requested, canonical_policy=canonical,
        projection=post_cold_increment_projection(paths, expected, retained),
    )
