from __future__ import annotations

from contextlib import nullcontext
from typing import cast

import html_performance_host_load as host_load
import produce_html_performance_evidence as producer
import produce_html_performance_evidence as typed_producer
import verify_html_performance_evidence as gate
from html_measurement_fixture_batch import BatchFixture
from html_performance_host_load_test_support import cpu_times


class CpuResumeTest(BatchFixture):
    def test_resume_requires_original_context_at_both_boundaries(self) -> None:
        batch, bundle_path = self.create_batch(condition_ids=())
        receipt = gate.read_json(batch / "batch-receipt.json")
        bundle = gate.Bundle(bundle_path)
        source = bundle.json(gate._object(receipt["source"], "source refs")["before"])
        stable = cast(typed_producer.ContextSnapshot, {"stable": True})
        changed = cast(typed_producer.ContextSnapshot, {"stable": False})
        for before, after, error in (
            (stable, stable, None),
            (changed, stable, "resume context-before differs"),
            (stable, changed, "resume context-end differs"),
        ):
            with self.subTest(error=error):
                expectation = self.assertRaisesRegex(ValueError, error) if error else nullcontext()
                with expectation:
                    producer._validate_resume_batch(
                        receipt, bundle, [], head="a" * 40,
                        source=source, before_context=before,
                        after_context=after, arms={},
                    )

    def test_resume_rejects_old_or_modified_worker_load_before_measurement(self) -> None:
        valid = {"schema": "krr-host-cpu-busy-v1", "method": "psutil.cpu_times_percent",
                 "version": "7.2.2", "sampleIntervalSeconds": host_load.INTERVAL_SECONDS,
                 "intervalBeforeSeconds": host_load.INTERVAL_SECONDS, "intervalDuringSeconds": 1.0,
                 "cpuTimesBefore": cpu_times(10.0, 90.0),
                 "cpuTimesDuring": cpu_times(10.0, 90.0)}
        for index, tag in enumerate((valid, None, {**valid, "method": "loadavg"},
                                     {**valid, "intervalDuringSeconds": 0.0})):
            with self.subTest(index=index):
                root = self.root / f"cpu-resume-{index}"
                worker: gate.JsonObject = {"accepted": True, "loadRatioBefore": 0.1, "loadRatioAfter": 0.1}
                if tag is not None:
                    worker["hostLoad"] = tag
                pin = producer.write(root / "attempt.json", worker)
                manifest = producer.write(root / "manifest.json", {
                    "order": [{"workerAttempts": [{**worker, "attemptRecord": pin}]}],
                })
                bundle_path = root / "bundle"
                producer.write_transport_bundle(bundle_path, "a" * 40, [pin, manifest], [])
                bundle = gate.Bundle(bundle_path)
                attempt = {"pairManifest": manifest}
                expectation = nullcontext() if index == 0 else self.assertRaises(ValueError)
                with expectation:
                    producer._require_cpu_busy_resume(bundle, [attempt])

    def test_resume_retains_unobserved_retry_and_later_valid_worker(self) -> None:
        root = self.root / "cpu-resume-retry"
        tag: gate.JsonObject = {"schema": "krr-host-cpu-busy-v1", "method": "psutil.cpu_times_percent",
            "version": "7.2.2", "sampleIntervalSeconds": host_load.INTERVAL_SECONDS,
            "intervalBeforeSeconds": host_load.INTERVAL_SECONDS,
            "cpuTimesBefore": cpu_times(10.0, 90.0)}
        rows: list[gate.JsonObject] = [
            {"accepted": False, "reason": "host load observation unavailable", "loadRatioBefore": 0.1,
             "loadRatioAfter": None, "hostLoad": {**tag, "intervalDuringSeconds": 1.0,
                                                     "cpuTimesDuring": cpu_times(0.0, 0.0)}},
            {"accepted": True, "loadRatioBefore": 0.1, "loadRatioAfter": 0.1,
             "hostLoad": {**tag, "intervalDuringSeconds": 1.0,
                          "cpuTimesDuring": cpu_times(10.0, 90.0)}},
        ]
        pins = [producer.write(root / f"attempt-{index}.json", row) for index, row in enumerate(rows)]
        manifest = producer.write(root / "manifest.json", {
            "order": [{"workerAttempts": [{**row, "attemptRecord": pin}
                                          for row, pin in zip(rows, pins, strict=True)]}],
        })
        bundle_path = root / "bundle"
        producer.write_transport_bundle(bundle_path, "a" * 40, [*pins, manifest], [])
        producer._require_cpu_busy_resume(gate.Bundle(bundle_path), [{"pairManifest": manifest}])
