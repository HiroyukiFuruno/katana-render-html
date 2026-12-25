"""再判定に用いる共通の計測データと指定世代のメモリ判定を組み立てる。"""
from __future__ import annotations

import html_performance_memory_evidence as memory_evidence
from html_verification_context import JsonObject, gate
from html_verification_measurements import MeasurementFixture


def memory_policy_fixture(
    fixture: MeasurementFixture, retention: list[float], *, version: str = "html-memory-v3",
) -> tuple[JsonObject, JsonObject]:
    expected = gate.read_json(fixture.expected_paths[0])
    expected["memoryRetentionRef"] = {"path": "/retention", "sha256": "a" * 64}
    policy = memory_evidence.evaluate_paired(
        fixture.report_paths[0], expected, retention, policy_version=version,
    )
    return expected, {"memoryPolicy": policy}
