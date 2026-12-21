from __future__ import annotations

import subprocess
from collections.abc import Callable, Mapping
from pathlib import Path
from typing import cast

import verify_html_performance_evidence as gate
from html_production_budget import _require_batch_budget
from html_production_build_types import ArmBuildResult
from html_production_interruption import WorkerHostLoadExhausted
from html_production_limits import MAX_WORKER_ATTEMPTS
from html_production_worker_files import worker_sample, write_exclusive
from html_production_worker_observation import observe_worker_attempt


def collect_worker_sample(
    build: ArmBuildResult,
    sample: int,
    fixture: Path,
    report_path: Path,
    plan_path: Path,
    width: int,
    height: int,
    scale: int,
    cwd: Path,
    env: Mapping[str, str],
    log_directory: Path,
    attempts_directory: Path,
    failure_sink: Callable[[list[gate.JsonObject]], None] | None = None,
    *,
    batch_deadline: float | None = None,
    capture_runtime_execution: bool = False,
) -> tuple[gate.JsonObject, dict[str, float], list[gate.JsonObject]]:
    attempts: list[gate.JsonObject] = []

    def preserve_failure() -> None:
        if failure_sink is not None:
            failure_sink(attempts)

    for attempt in range(1, MAX_WORKER_ATTEMPTS + 1):
        _require_batch_budget(batch_deadline)
        if capture_runtime_execution:
            observation = observe_worker_attempt(build, sample, attempt, fixture,
                report_path, plan_path, width, height, scale, cwd, env, log_directory,
                batch_deadline=batch_deadline, capture_runtime_execution=True)
        else:
            observation = observe_worker_attempt(build, sample, attempt, fixture,
                report_path, plan_path, width, height, scale, cwd, env, log_directory,
                batch_deadline=batch_deadline)
        record = observation.record
        result = observation.result
        if observation.error is None and record.get("reason") is None and result is not None:
            try:
                payload = worker_sample(result.stdout, sample, {"width": width, "height": height,
                                                                 "scale": scale})
            except BaseException as error:
                record["reason"] = "worker sample invalid"
                record["errorType"] = type(error).__name__
                pin = write_exclusive(attempts_directory / f"attempt-{sample}-{attempt}.json", record)
                record["attemptRecord"] = pin
                attempts.append(record)
                preserve_failure()
                raise
            record["accepted"] = True
            pin = write_exclusive(attempts_directory / f"attempt-{sample}-{attempt}.json", record)
            record["attemptRecord"] = pin
            attempts.append(record)
            return payload, {"before": cast(float, record["loadRatioBefore"]),
                             "after": cast(float, record["loadRatioAfter"])}, attempts
        pin = write_exclusive(attempts_directory / f"attempt-{sample}-{attempt}.json", record)
        record["attemptRecord"] = pin
        attempts.append(record)
        if observation.error is not None:
            preserve_failure()
            raise observation.error
        if result is not None and result.returncode != 0:
            preserve_failure()
            raise subprocess.CalledProcessError(result.returncode, result.args,
                                                output=result.stdout, stderr=result.stderr)
        if record.get("reason") == "worker binary changed during measurement":
            preserve_failure()
            raise ValueError("worker binary changed during measurement")
        if record.get("reason") == "worker binary changed before measurement":
            preserve_failure()
            raise ValueError("frozen build binary changed before measurement")
        if record.get("reason") not in {"host load exceeded limit", "host load observation unavailable"}:
            preserve_failure()
            raise ValueError("worker sample invalid")
        if attempt == MAX_WORKER_ATTEMPTS:
            preserve_failure()
            if record.get("reason") == "host load observation unavailable":
                raise WorkerHostLoadExhausted("host CPU observation remained unavailable after three attempts")
            raise WorkerHostLoadExhausted("host load remained above limit after three attempts")
    preserve_failure()
    raise ValueError("worker attempt loop ended without a sample")
