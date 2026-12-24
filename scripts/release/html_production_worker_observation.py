from __future__ import annotations

import math
import subprocess
from collections.abc import Mapping
from contextlib import AbstractContextManager
from pathlib import Path
from types import TracebackType

import html_performance_host_load as host_load
import html_performance_inventory as inventory_ops
import verify_html_performance_evidence as gate
from html_production_budget import _require_batch_budget
from html_production_build_types import ArmBuildResult
from html_production_limits import MAX_WORKER_LOAD
from html_production_observation_windows import ObservationWindows
from html_production_pins import FilePin
from html_production_process import WorkerAttemptObservation, _measurement_command
from html_production_quiet_window import await_quiet
from html_production_worker_files import (
    binary_sha_or_none,
    worker_started_from_lifecycle,
)


class _DeferredFailure(AbstractContextManager["_DeferredFailure"]):
    """中断も試行記録に残し、保存後に呼び出し側で元の例外を送出する。"""

    error: BaseException | None = None

    def __exit__(
        self, kind: type[BaseException] | None, error: BaseException | None,
        traceback: TracebackType | None,
    ) -> bool:
        self.error = error
        return error is not None


def observe_worker_attempt(
    build: ArmBuildResult,
    sample: int,
    attempt: int,
    fixture: Path,
    report_path: Path,
    plan_path: Path,
    width: int,
    height: int,
    scale: int,
    cwd: Path,
    env: Mapping[str, str],
    log_directory: Path,
    *,
    batch_deadline: float | None = None,
    capture_runtime_execution: bool = False,
    windows: ObservationWindows | None = None,
) -> WorkerAttemptObservation:
    probe = (await_quiet(batch_deadline, attempt=attempt) if windows is None
             else windows.begin(sample, attempt, batch_deadline))
    load_before = probe.before
    gate.require(math.isfinite(load_before) and 0 <= load_before <= MAX_WORKER_LOAD,
                 "worker pre-load did not reach quiet limit")
    # 同じ試行の前後でバイナリ全体を二度読まず、変更時は改めてハッシュを取得する。
    binary_cache: inventory_ops.DigestCache = {}
    binary_before = binary_sha_or_none(build.binary, binary_cache)
    if binary_before != build.binary_sha256:
        return WorkerAttemptObservation({
            "sample": sample, "attempt": attempt, "loadRatioBefore": load_before,
            "loadRatioAfter": None, "binarySha256Before": binary_before,
            "hostLoad": host_load.metadata(probe, None, None),
            "binarySha256After": None, "actualExit": None,
            "workerStarted": False, "accepted": False,
            "reason": "worker binary changed before measurement",
        }, None, None)
    _require_batch_budget(batch_deadline)
    argv = [str(build.binary), "--worker", str(sample), str(fixture), str(report_path),
            str(plan_path), str(width), str(height), str(scale)]
    lifecycle_paths: list[Path] = []
    runtime_observations: list[gate.JsonObject] = []
    result: subprocess.CompletedProcess[bytes] | None = None
    with _DeferredFailure() as worker:
        if capture_runtime_execution:
            result = _measurement_command(argv, cwd=cwd, env=env, role="worker",
                log_directory=log_directory, check=False, lifecycle_sink=lifecycle_paths.append,
                runtime_execution_sink=runtime_observations.append)
        else:
            result = _measurement_command(argv, cwd=cwd, env=env, role="worker",
                log_directory=log_directory, check=False, lifecycle_sink=lifecycle_paths.append)
    error = worker.error
    lifecycle: FilePin | None = None
    if len(lifecycle_paths) == 1:
        lifecycle_path = lifecycle_paths[0]
        lifecycle = {"path": str(lifecycle_path.resolve()), "sha256": gate.sha256(lifecycle_path)}
    actual_exit = result.returncode if result is not None else None
    if capture_runtime_execution and result is None and len(lifecycle_paths) == 1:
        saved = gate.read_json(lifecycle_paths[0])
        exit_value = saved.get("exitCode")
        if type(exit_value) is int:
            actual_exit = exit_value
    worker_started: bool | None = True if result is not None else None
    if result is None and len(lifecycle_paths) == 1:
        worker_started = worker_started_from_lifecycle(lifecycle_paths[0])
    load_after: float | None = None
    during_seconds: float | None = None
    during_times: dict[str, float] | None = None
    load_error: BaseException | None = None
    if worker_started is True:
        with _DeferredFailure() as observation:
            if windows is None:
                load_after, during_seconds, during_times = host_load.finish(probe)
            else:
                load_after, during_seconds, during_times = windows.finish(
                    probe, sample, prefetch=error is None and actual_exit == 0,
                )
        load_error = observation.error
        if isinstance(load_error, host_load.NoObservation):
            during_seconds, during_times = load_error.interval_seconds, load_error.times
        elif error is None:
            error = load_error
    binary_after = binary_sha_or_none(build.binary, binary_cache)
    record: gate.JsonObject = {
        "sample": sample, "attempt": attempt, "loadRatioBefore": load_before,
        "loadRatioAfter": load_after,
        "hostLoad": host_load.metadata(probe, during_seconds, during_times),
        "binarySha256Before": binary_before, "binarySha256After": binary_after,
        "actualExit": actual_exit, "lifecycle": lifecycle,
        "workerStarted": worker_started, "accepted": False,
    }
    if capture_runtime_execution and len(runtime_observations) == 1:
        record["runtimeExecution"] = runtime_observations[0]
    elif capture_runtime_execution and error is None:
        error = ValueError("worker runtime execution observation missing")
    if error is not None:
        record["reason"] = ("host load observation failed" if load_error is error
                            else "worker command raised")
        record["errorType"] = type(error).__name__
        if load_error is not None:
            record["hostLoadErrorType"] = type(load_error).__name__
    elif result is not None and result.returncode != 0:
        record["reason"] = "worker command exited nonzero"
    elif binary_after != build.binary_sha256:
        record["reason"] = "worker binary changed during measurement"
    elif isinstance(load_error, host_load.NoObservation):
        record["reason"] = "host load observation unavailable"
        record["hostLoadErrorType"] = type(load_error).__name__
    elif load_after is None or not math.isfinite(load_after) or not 0 <= load_after <= MAX_WORKER_LOAD:
        record["reason"] = "host load exceeded limit"
    return WorkerAttemptObservation(record, result, error)
