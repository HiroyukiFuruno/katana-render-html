from __future__ import annotations

import math
import subprocess
from collections.abc import Mapping, Sequence
from pathlib import Path
from typing import cast

import verify_html_performance_evidence as gate
from html_production_contracts import ExpectedPerformance
from html_production_limits import MAX_WORKER_LOAD
from html_production_pins import FilePin


def _closed_nonzero_baseline_failure(
    attempts: Sequence[gate.JsonObject], error: BaseException,
    expected: ExpectedPerformance,
) -> bool:
    fragment = gate.non_comparable_baseline_fragment(expected)
    if (fragment is None or not isinstance(error, subprocess.CalledProcessError)
            or type(error.returncode) is not int or error.returncode != 1 or not attempts):
        return False
    record = attempts[-1]
    actual_exit = record.get("actualExit")
    lifecycle_value = record.get("lifecycle")
    expected_baseline = gate.baseline_arm_id(expected)
    expected_arms = gate._object(expected.get("arms"), "expected arms")
    expected_arm = gate._object(expected_arms.get(expected_baseline), "expected baseline arm")
    expected_binary = expected_arm.get("binary_sha256")
    if (type(actual_exit) is not int or actual_exit != 1
            or actual_exit != error.returncode or record.get("workerStarted") is not True
            or record.get("sample") != 0 or record.get("attempt") != 1
            or record.get("reason") != "worker command exited nonzero"
            or record.get("binarySha256Before") != expected_binary
            or record.get("binarySha256After") != expected_binary
            or not isinstance(lifecycle_value, dict)):
        return False
    for key in ("loadRatioBefore", "loadRatioAfter"):
        value = record.get(key)
        if (isinstance(value, bool) or not isinstance(value, (int, float))
                or not math.isfinite(value) or not 0 <= value <= MAX_WORKER_LOAD):
            return False
    lifecycle_pin = cast(FilePin, lifecycle_value)
    try:
        lifecycle_path = Path(lifecycle_pin["path"])
        if gate.sha256(lifecycle_path) != lifecycle_pin["sha256"]:
            return False
        lifecycle = gate._object(gate.read_json(lifecycle_path), "worker lifecycle")
        identity = gate._object(lifecycle.get("identity"), "worker identity")
        pid = identity.get("pid")
        streams = _lifecycle_worker_streams(lifecycle)
    except (KeyError, OSError, TypeError, ValueError):
        return False
    stdout, stderr = streams
    expected_error = (
        f'Error: RuntimeFailure {{ error: "navigation is not allowed: {fragment}" }}'
    ).encode()
    return (type(pid) is int and pid > 0 and lifecycle.get("role") == "worker"
            and lifecycle.get("groupClosed") is True
            and lifecycle.get("rawFdsClosed") is True
            and lifecycle.get("failure") is None
            and lifecycle.get("cleanupFailure") is None
            and lifecycle.get("exitCode") == actual_exit
            and error.output == stdout and error.stderr == stderr
            and stderr.splitlines() == [expected_error])


def _lifecycle_worker_streams(lifecycle: Mapping[str, object]) -> tuple[bytes, bytes]:
    raw = gate._objects(lifecycle.get("raw"), "worker lifecycle raw files")
    if len(raw) != 2:
        raise ValueError("worker lifecycle raw file count differs")
    streams: dict[str, bytes] = {}
    for item in raw:
        path = Path(gate._text(item.get("path"), "worker lifecycle raw path"))
        checksum = gate._text(item.get("sha256"), "worker lifecycle raw SHA")
        if (not path.is_absolute() or path.resolve() != path or path.is_symlink()
                or not path.is_file() or gate.sha256(path) != checksum):
            raise ValueError("worker lifecycle raw file differs")
        if path.name == "stdout.raw":
            streams["stdout"] = path.read_bytes()
        elif path.name == "stderr.raw":
            streams["stderr"] = path.read_bytes()
    if set(streams) != {"stdout", "stderr"}:
        raise ValueError("worker lifecycle stream names differ")
    return streams["stdout"], streams["stderr"]


def _worker_failure_can_continue(
    arm: str, attempts: Sequence[gate.JsonObject], error: BaseException,
    expected: ExpectedPerformance,
) -> bool:
    return arm == "baseline" and _closed_nonzero_baseline_failure(attempts, error, expected)


def _baseline_slot_is_missing(
    arm: str, baseline_failure: gate.JsonObject | None,
) -> bool:
    return arm == "baseline" and baseline_failure is not None
