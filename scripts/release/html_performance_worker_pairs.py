"""測定の各試行のCPU観測と、再開時に使う計測済みの範囲を照合する。"""
from __future__ import annotations

import math
from pathlib import Path
from typing import TYPE_CHECKING

from html_performance_worker_output import invocation_order

if TYPE_CHECKING:
    from verify_html_performance_evidence import Bundle, JsonObject


def _cpu_attempt(bundle: Bundle, row: JsonObject, expected: JsonObject, order: JsonObject,
                 report: JsonObject) -> tuple[int, bool, float, float | None]:
    import json

    from html_performance_host_load import NoObservation, ratio_from_times
    from verify_html_performance_evidence import (
        _integer,
        _number,
        _numeric,
        _object,
        _objects,
        _validate_worker_lifecycle_identity,
        require,
        unique_object,
    )

    reference = _object(row.get("attemptRecord"), "host-load attempt record")
    saved = bundle.json(reference)
    require(saved == {key: value for key, value in row.items() if key != "attemptRecord"},
            "host-load attempt record differs")
    tag = _object(row.get("hostLoad"), "host-load method")
    require(set(tag) == {"schema", "method", "version", "sampleIntervalSeconds",
                         "intervalBeforeSeconds", "intervalDuringSeconds",
                         "cpuTimesBefore", "cpuTimesDuring"}
            and tag.get("schema") == "krr-host-cpu-busy-v1"
            and tag.get("method") == "psutil.cpu_times_percent" and tag.get("version") == "7.2.2"
            and _number(tag.get("sampleIntervalSeconds"), "sample interval") == 1.0
            and 0.999 <= _number(tag.get("intervalBeforeSeconds"), "before interval") <= 900,
            "host-load method or interval differs")
    before = float(_numeric(row.get("loadRatioBefore"), "host-load before"))
    accepted = row.get("accepted")
    if not isinstance(accepted, bool):
        raise ValueError("host-load worker acceptance differs")
    require(math.isfinite(before) and 0 <= before <= 0.25, "host-load worker value differs")
    require(1.0 <= _number(tag.get("intervalDuringSeconds"), "during interval") <= 900
            and row.get("workerStarted") is True, "host-load during interval differs")
    require(before == ratio_from_times(tag.get("cpuTimesBefore")),
            "host-load before percentage differs from recorded CPU times")
    during: float | None = None
    if row.get("reason") == "host load observation unavailable":
        values = _object(tag.get("cpuTimesDuring"), "unobserved CPU times")
        require(not accepted and row.get("hostLoadErrorType") == "NoObservation"
                and row.get("loadRatioAfter") is None and bool(values)
                and all(type(value) in (int, float) and value == 0 for value in values.values()),
                "unobserved host-load record differs")
        try:
            ratio_from_times(values)
        except NoObservation:
            pass
        else:
            raise ValueError("unobserved host-load counters are not empty")
    else:
        during = float(_numeric(row.get("loadRatioAfter"), "host-load during"))
        require(math.isfinite(during) and 0 <= during <= 1
                and during == ratio_from_times(tag.get("cpuTimesDuring")),
                "host-load during percentage differs from recorded CPU times")
    binary_sha = order.get("executable_sha256")
    require(isinstance(binary_sha, str) and row.get("binarySha256Before") == binary_sha
            and row.get("binarySha256After") == binary_sha and row.get("actualExit") == 0,
            "host-load worker binary or exit differs")
    lifecycle = bundle.json(row.get("lifecycle"))
    require(lifecycle.get("schema") == "krr-performance-command-lifecycle-v1",
            "host-load worker lifecycle differs")
    sample = _integer(row.get("sample"), "host-load sample")
    _validate_worker_lifecycle_identity(
        expected, invocation_order(expected, order), lifecycle, sample=sample, exit_code=0,
    )
    if accepted:
        require(during is not None and during <= 0.25, "accepted host-load worker exceeds limit")
        raw = _objects(lifecycle.get("raw"), "worker lifecycle raw streams")
        stdout = [item for item in raw if Path(str(item.get("path"))).name == "stdout.raw"]
        stderr = [item for item in raw if Path(str(item.get("path"))).name == "stderr.raw"]
        require(len(raw) == 2 and len(stdout) == len(stderr) == 1,
                "worker lifecycle raw stream count differs")
        payload = json.loads(bundle.file(stdout[0]).read_bytes(), object_pairs_hook=unique_object)
        bundle.file(stderr[0])
        samples = _objects(report.get("samples"), "worker report samples")
        require(sample in range(len(samples)) and payload == samples[sample],
                "worker stdout differs from report sample")
    else:
        require((row.get("reason") == "host load exceeded limit" and during is not None and during > 0.25)
                or (row.get("reason") == "host load observation unavailable" and during is None),
                "unaccepted host-load worker differs")
    return sample, accepted, before, during


def verify_cpu_worker_pair(
    bundle: Bundle, expected: JsonObject, order: JsonObject, report: JsonObject,
    *, sample_count: int = 5,
) -> None:
    from verify_html_performance_evidence import _objects, require

    workers = _objects(order.get("workerAttempts", []), "host-load worker attempts")
    loads = _objects(order.get("workerLoads"), "host-load accepted loads")
    require(0 < sample_count <= 5 and len(loads) == sample_count and bool(workers),
            "CPU host-load attempts missing")
    accepted: list[dict[str, float]] = []
    next_attempt = 1
    for worker in workers:
        sample, ok, before, during = _cpu_attempt(bundle, worker, expected, order, report)
        require(sample in range(sample_count), "host-load sample differs")
        # 採取側は現在のサンプルを採用してから次の番号へ進む。
        require(sample == len(accepted) and worker.get("attempt") == next_attempt
                and next_attempt <= 3, "host-load retry order differs")
        if ok:
            if during is None:
                raise ValueError("accepted host-load observation missing")
            accepted.append({"before": before, "after": during})
            next_attempt = 1
        else:
            next_attempt += 1
    require(len(accepted) == sample_count and loads == accepted, "host-load accepted observations differ")


def verify_partial_worker_pairs(bundle: Bundle, expected: JsonObject, manifest: JsonObject) -> None:
    """途中再開でも完了済みの各グループに正式laneと同じ試行照合を適用する。"""
    from verify_html_performance_evidence import (
        _object,
        _objects,
        _text,
        _validate_report,
        require,
    )

    pins = _objects(expected.get("reportPins"), "partial host-load report pins")
    orders = _objects(manifest.get("order"), "partial host-load pair order")
    has_incomplete_pair = "incompletePair" in manifest
    require(manifest.get("measurement_status") == "fixedReference"
            and manifest.get("measurement_executed") is True
            and (bool(orders) or has_incomplete_pair) and len(orders) < 5 and len(pins) == len(orders),
            "partial host-load report count differs")
    catalog = _object(expected.get("catalogCondition"), "partial catalog condition")
    provenance = _object(expected.get("provenance"), "partial worker provenance")
    require(manifest.get("condition_id") == catalog.get("condition_id")
            and manifest.get("input_sha256") == expected.get("fixture_sha256")
            and manifest.get("environment_sha256") == provenance.get("environment_sha256"),
            "partial host-load condition inputs differ")
    for pair, (order, pin) in enumerate(zip(orders, pins, strict=True)):
        require(type(order.get("pair_index")) is int and order["pair_index"] == pair
                and order.get("arm") == "candidate", "partial host-load pair order differs")
        path = _text(pin.get("path"), "partial host-load report path")
        require(order.get("output") == path and Path(path).name == f"candidate-{pair}.json",
                "partial host-load report path differs")
        report = bundle.json(pin)
        arm, samples = _validate_report(report, expected)
        require(arm == "candidate" and type(report.get("pair_index")) is int
                and report["pair_index"] == pair and report.get("measurement_executed") is True
                and not report.get("failure") and report.get("sample_count") == 5
                and [sample.get("sample") for sample in samples] == list(range(5)),
                "partial host-load report is incomplete")
        verify_cpu_worker_pair(bundle, expected, order, report)
    if has_incomplete_pair:
        incomplete = _object(manifest["incompletePair"], "incomplete worker pair")
        require(set(incomplete) == {"order", "report"}, "incomplete worker pair fields differ")
        order = _object(incomplete["order"], "incomplete worker order")
        pair = len(orders)
        require(type(order.get("pair_index")) is int and order["pair_index"] == pair
                and order.get("arm") == "candidate", "incomplete worker pair order differs")
        output = Path(_text(order.get("output"), "incomplete worker output"))
        require(output.is_absolute() and output.name == f"candidate-{pair}.json",
                "incomplete worker output path differs")
        report = bundle.json(incomplete["report"])
        arm, samples = _validate_report(report, expected)
        count = len(samples)
        require(arm == "candidate" and type(report.get("pair_index")) is int
                and report["pair_index"] == pair and report.get("measurement_executed") is True
                and not report.get("failure") and type(report.get("sample_count")) is int
                and report["sample_count"] == count
                and 0 < count < 5 and [sample.get("sample") for sample in samples] == list(range(count)),
                "incomplete worker sample prefix differs")
        verify_cpu_worker_pair(bundle, expected, order, report, sample_count=count)
