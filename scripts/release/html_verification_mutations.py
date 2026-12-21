from __future__ import annotations

from html_verification_context import JsonObject, gate
from html_verification_objects import json_array_at, json_object, json_object_at


def modify_measurement(report: JsonObject, phase: str, metric: str, value: int) -> None:
    for sample in json_array_at(report, "samples"):
        measured = json_object_at(sample, "phases", phase)
        if phase in ("post_operation", "same_session_resize"):
            measured = json_object_at(measured, "measurement")
        measured[metric] = value


def add_cold_open_tail(report: JsonObject) -> None:
    samples = json_array_at(report, "samples")
    for sample in samples[-2:]:
        json_object_at(sample, "phases", "cold_open")["elapsed_ms"] = 1000


def remove_full_y_phase(report: JsonObject) -> None:
    json_object_at(report, "samples", 0, "phases").pop("full_y")


def violate_quiet_load(manifest: JsonObject) -> None:
    json_object_at(manifest, "order", 0)["load_ratio_after"] = 0.3
    workers = json_array_at(manifest, "order", 0, "workerLoads")
    json_object(workers[-1])["after"] = 0.3


def _set_policy_test_field(value: JsonObject, field: str, replacement: object) -> None:
    policy = gate._object(value["policy"], "measurement policy")
    tests = gate._object(policy["tests"], "paired tests")
    cold_open = gate._object(tests["cold_open"], "cold-open tests")
    elapsed = gate._object(cold_open["elapsed_ms"], "cold-open elapsed test")
    elapsed[field] = replacement
