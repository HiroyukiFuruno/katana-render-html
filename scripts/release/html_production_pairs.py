from __future__ import annotations

from collections.abc import Callable, Mapping
from pathlib import Path
from typing import cast

import verify_html_performance_evidence as gate
from html_production_budget import _require_batch_budget
from html_production_build_types import ArmBuildResult
from html_production_catalog_types import Viewport
from html_production_contracts import ExpectedPerformance
from html_production_encoding import write
from html_production_interruption import BatchBudgetExhausted, WorkerHostLoadExhausted
from html_production_observation_windows import observation_windows
from html_production_pins import FilePin
from html_production_provenance_types import ArmPin
from html_production_report import _build_worker_report
from html_production_sample import collect_worker_sample
from html_production_sample_prefix import WorkerPrefix, restore_worker_prefix
from html_production_worker_environment import _performance_worker_environment
from html_production_worker_failure import (
    _baseline_slot_is_missing,
    _worker_failure_can_continue,
)
from html_production_worker_files import (
    _append_worker_attempt_pins,
    worker_attempts_directory,
    write_exclusive,
)
from html_production_worker_types import (
    CompletedWorkerPair,
    ConditionWorkerCollection,
    IncompleteWorkerPair,
)


def _collect_condition_worker_pairs(
    *, folder: Path, row: Mapping[str, object], expected: ExpectedPerformance,
    fixture: Path, plan_path: Path, width: int, height: int, viewport: Viewport,
    builds: Mapping[str, ArmBuildResult], binaries: Mapping[str, Path],
    arms: Mapping[str, ArmPin], root: Path, lifecycle: Path, lock: Path,
    snapshot: FilePin, environment_sha: str, batch_deadline: float | None = None,
    capture_runtime_execution: bool = False, same_binary_control: bool = False,
    frozen_reference_candidate: bool = False,
    overlap_observations: bool = False,
    resumed_pairs: Mapping[int, CompletedWorkerPair] | None = None,
    resumed_incomplete: IncompleteWorkerPair | None = None,
    on_completed_pair: Callable[[CompletedWorkerPair], None] | None = None,
    on_incomplete_pair: Callable[[gate.JsonObject], None] | None = None,
) -> ConditionWorkerCollection:
    gate.require(not (frozen_reference_candidate and same_binary_control),
                 "a fixed-reference candidate cannot be used as a same-binary control")
    if same_binary_control:
        gate.require(builds["baseline"] == builds["candidate"]
                     and binaries["baseline"] == binaries["candidate"] == builds["candidate"].binary
                     and arms["candidate"]["binary_sha256"] == builds["candidate"].binary_sha256,
                     "same-binary diagnostic workers differ")
    order: list[gate.JsonObject] = []
    reports: list[Path] = []
    report_pins: list[FilePin] = []
    failures: list[gate.JsonObject] = []
    worker_attempt_pins: list[FilePin] = []
    baseline_failure: gate.JsonObject | None = None
    actual_phase_records = 0
    gate.require(frozen_reference_candidate or (resumed_pairs is None and on_completed_pair is None
                                              and resumed_incomplete is None and on_incomplete_pair is None),
                 "partial worker pairs require a fixed reference")
    gate.require(resumed_pairs is None or set(resumed_pairs) <= set(range(5)),
                 "resumed worker pair outside condition")
    for pair in range(5):
        _require_batch_budget(batch_deadline)
        if resumed_pairs is not None and pair in resumed_pairs:
            resumed = resumed_pairs[pair]
            order.append(resumed.order)
            reports.append(resumed.report_path)
            report_pins.append(resumed.report)
            worker_attempt_pins.extend(resumed.attempts)
            actual_phase_records += len(gate.PHASES) * 5
            if on_completed_pair is not None:
                on_completed_pair(resumed)
            continue
        execution_order = (("candidate",) if frozen_reference_candidate else
                           ("baseline", "candidate") if pair % 2 == 0 else ("candidate", "baseline"))
        for arm in execution_order:
            _require_batch_budget(batch_deadline)
            binary = binaries[arm]
            report_path = folder / "reports" / f"{arm}-{pair}.json"
            raw_arm = ("candidate" if same_binary_control else gate.baseline_arm_id(expected)) \
                if arm == "baseline" else arm
            if _baseline_slot_is_missing(arm, baseline_failure):
                missing_failure: gate.JsonObject = {"status": "missing",
                    "reason": "baseline skipped after known fragment refusal",
                    "afterFailure": baseline_failure}
                failures.append(missing_failure)
                report = _build_worker_report(expected, row, arms, raw_arm, pair, viewport,
                                              [], missing_failure)
                report_pin = write(report_path, report)
                report_pins.append(report_pin)
                reports.append(report_path)
                order.append({"arm": arm, "pair_index": pair, "executable": str(binary),
                    "executable_sha256": arms[raw_arm]["binary_sha256"],
                    "output": str(report_path), "load_ratio_before": None,
                    "load_ratio_after": None, "workerLoads": [], "workerAttempts": [],
                    "status": "missing", "failure": missing_failure})
                continue
            provenance = expected["provenance"]
            environment = _performance_worker_environment(
                provenance["rustc"], provenance["cargo"],
                environment_sha, lock, snapshot)
            failed_attempts: list[gate.JsonObject] = []
            reusing_prefix = resumed_incomplete is not None and resumed_incomplete.order["pair_index"] == pair
            if reusing_prefix and resumed_incomplete is not None:
                prefix = restore_worker_prefix(resumed_incomplete, arm, binary, arms[raw_arm]["binary_sha256"])
                worker_attempt_pins.extend(prefix.attempt_pins())
            else:
                prefix = WorkerPrefix(report_path, [], [], [])
            worker_output, samples, loads, worker_attempts = prefix
            try:
                with observation_windows(overlap_observations and frozen_reference_candidate) as windows:
                    for sample in range(len(samples), 5):
                        payload, sample_load, sample_attempts = collect_worker_sample(
                            builds[arm], sample, fixture, worker_output, plan_path, width, height,
                            viewport["scale"], root, environment, lifecycle,
                            worker_attempts_directory(folder, arm, pair), failed_attempts.extend,
                            batch_deadline=batch_deadline, capture_runtime_execution=capture_runtime_execution,
                            windows=windows,
                        )
                        samples.append(payload)
                        loads.append(sample_load)
                        worker_attempts.extend(sample_attempts)
                        worker_attempt_pins.extend(
                            cast(FilePin, attempt["attemptRecord"]) for attempt in sample_attempts)
            except BaseException as error:
                if (on_incomplete_pair is not None and samples
                        and isinstance(error, (BatchBudgetExhausted, WorkerHostLoadExhausted))):
                    report = _build_worker_report(expected, row, arms, raw_arm, pair, viewport, samples, None)
                    on_incomplete_pair(prefix.save(
                        folder, arm, pair, binary, arms[raw_arm]["binary_sha256"], report,
                    ))
                if not _worker_failure_can_continue(arm, failed_attempts, error, expected):
                    raise
                _append_worker_attempt_pins(worker_attempt_pins, failed_attempts)
                failed_record = failed_attempts[-1]
                condition = gate._object(expected.get("catalogCondition"),
                                         "non-comparable catalog condition")
                condition_id = gate._text(condition.get("condition_id"),
                                          "non-comparable condition id")
                fragment = gate.non_comparable_baseline_fragment(expected)
                gate.require(fragment is not None,
                             "known baseline fragment refusal lost its condition binding")
                worker_attempts.extend(failed_attempts)
                failure_load = {"before": failed_record["loadRatioBefore"],
                                "after": failed_record["loadRatioAfter"]}
                failure: gate.JsonObject = {"status": "nonComparable",
                    "reason": "known baseline fragment navigation refusal",
                    "conditionId": condition_id, "fragment": fragment,
                    "sample": failed_record["sample"], "attempt": failed_record["attempt"],
                    "actualExit": failed_record["actualExit"],
                    "errorType": type(error).__name__}
                failures.append(failure)
                baseline_failure = failure
                actual_phase_records += len(gate.PHASES) * len(samples)
                report = _build_worker_report(expected, row, arms, raw_arm, pair, viewport,
                                              samples, failure)
                report_pin = write(report_path, report)
                report_pins.append(report_pin)
                reports.append(report_path)
                order.append({"arm": arm, "pair_index": pair, "executable": str(binary),
                    "executable_sha256": arms[raw_arm]["binary_sha256"],
                    "output": str(report_path),
                    "load_ratio_before": failed_record["loadRatioBefore"],
                    "load_ratio_after": failed_record["loadRatioAfter"],
                    "workerLoads": loads, "failedWorkerLoads": [failure_load],
                    "workerAttempts": worker_attempts,
                    "status": "nonComparable", "failure": failure})
                continue
            report = _build_worker_report(expected, row, arms, raw_arm, pair, viewport,
                                          samples, None)
            report_pin = write_exclusive(report_path, report) if reusing_prefix else write(report_path, report)
            report_pins.append(report_pin)
            reports.append(report_path)
            actual_phase_records += len(gate.PHASES) * len(samples)
            order.append({"arm": arm, "pair_index": pair, "executable": str(binary),
                "executable_sha256": arms[raw_arm]["binary_sha256"],
                "output": str(report_path), "load_ratio_before": max(x["before"] for x in loads),
                "load_ratio_after": max(x["after"] for x in loads),
                "workerLoads": loads, "workerAttempts": worker_attempts})
            if worker_output != report_path:
                order[-1]["workerOutput"] = str(worker_output)
            if on_completed_pair is not None:
                pins = tuple(cast(FilePin, attempt["attemptRecord"]) for attempt in worker_attempts)
                on_completed_pair(CompletedWorkerPair(order[-1], report_pin, report_path, pins))
    return ConditionWorkerCollection(order, reports, report_pins, failures,
                                     worker_attempt_pins, actual_phase_records)
