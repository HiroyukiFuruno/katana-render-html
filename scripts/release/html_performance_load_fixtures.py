"""Host-load method and immutable worker observation contracts."""
from __future__ import annotations

import copy
import json
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from typing import cast
from unittest.mock import patch

import html_performance_host_load_validation as host
import verify_html_performance_evidence as gate
from html_performance_host_load_test_support import cpu_times


class FixtureBundle:
    def __init__(self, order: list[gate.JsonObject], report: gate.JsonObject) -> None:
        self.order = order
        self.report = report

    def json(self, reference: object) -> gate.JsonObject:
        if reference == "manifest":
            return {"order": self.order}
        if reference == "expected":
            return {"reportPins": [{"testReport": True}], "catalogCondition": {"fixture_path": "/fixture"},
                    "operationPlanRef": {"path": "/plan"},
                    "viewport": {"width": 10, "height": 20, "scale": 1}}
        if reference == {"testReport": True}:
            return self.report
        return cast(gate.JsonObject, reference)

    def file(self, reference: object) -> Path:
        return Path(str(cast(gate.JsonObject, reference)["path"]))


def worker(sample: int, raw_root: Path) -> gate.JsonObject:
    folder = raw_root / str(sample)
    folder.mkdir(exist_ok=True)
    stdout = folder / "stdout.raw"
    stderr = folder / "stderr.raw"
    stdout.write_text(json.dumps({"sample": sample}), encoding="utf8")
    stderr.write_bytes(b"")
    record: gate.JsonObject = {
        "sample": sample, "attempt": 1, "accepted": True, "workerStarted": True, "actualExit": 0,
        "loadRatioBefore": 0.1, "loadRatioAfter": 0.2,
        "binarySha256Before": "b" * 64, "binarySha256After": "b" * 64,
        "lifecycle": {"schema": "krr-performance-command-lifecycle-v1", "role": "worker",
                      "exitCode": 0, "groupClosed": True, "rawFdsClosed": True,
                      "failure": None, "cleanupFailure": None, "identity": {"pid": 1},
                      "argv": ["/binary", "--worker", str(sample), "/fixture", "/output", "/plan", "10", "20", "1"],
                      "raw": [{"path": str(stdout)}, {"path": str(stderr)}]},
        "hostLoad": {"schema": "krr-host-cpu-busy-v1", "method": "psutil.cpu_times_percent",
                     "version": "7.2.2", "sampleIntervalSeconds": 1.0,
                     "intervalBeforeSeconds": 1.0, "intervalDuringSeconds": 1.1,
                     "cpuTimesBefore": cpu_times(10.0, 90.0),
                     "cpuTimesDuring": cpu_times(20.0, 80.0)},
    }
    return {**record, "attemptRecord": copy.deepcopy(record)}


class LoadFixture(unittest.TestCase):
    def setUp(self) -> None:
        temporary = TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.raw_root = Path(temporary.name)
        self.rows = [worker(i, self.raw_root) for i in range(5)]
        self.order: list[gate.JsonObject] = [{"workerAttempts": self.rows, "executable_sha256": "b" * 64,
                                              "executable": "/binary", "output": "/output",
                                              "workerLoads": [{"before": 0.1, "after": 0.2}
                                                              for _ in range(5)]}]
        self.bundle = cast(gate.Bundle, FixtureBundle(self.order, {"samples": [{"sample": i} for i in range(5)]}))
        self.records = {host.PRODUCER: ("p" * 64, 1), host.ADAPTER: ("a" * 64, 1),
                        host.FREEZE_HELPER: (host.FREEZE_HELPER_SHA256, 1)}
        self.pins = patch.multiple(host, CPU_PRODUCER_SHA256="p" * 64, CPU_ADAPTER_SHA256="a" * 64)
        self.pins.start()
        self.addCleanup(self.pins.stop)

    def verify(self) -> None:
        host.verify_catalog_host_load(self.bundle, [{"pairManifest": "manifest", "expected": "expected"}], self.records)

    def _use_retry_attempts(self, first: gate.JsonObject) -> None:
        first["attemptRecord"] = {key: copy.deepcopy(value) for key, value in first.items()
                                  if key != "attemptRecord"}
        second = worker(0, self.raw_root)
        second["attempt"] = 2
        cast(gate.JsonObject, second["attemptRecord"])["attempt"] = 2
        self.order[0]["workerAttempts"] = [first, second, *[worker(i, self.raw_root) for i in range(1, 5)]]
