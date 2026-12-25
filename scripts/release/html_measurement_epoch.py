from __future__ import annotations

import json
import subprocess
from unittest.mock import patch

import produce_html_performance_evidence as producer
import verify_html_performance_evidence as gate
from html_measurement_fixture_epoch import EpochFixture


class EpochTest(EpochFixture):
    def test_fixed_origin_and_dirty_live_checkout_are_distinct(self) -> None:
        result = self.run_context()
        self.assertEqual(result["schema"], "krr-html-performance-context-epoch-v3")
        self.assertEqual(result["epochOrigin"]["source"], self.source)
        self.assertEqual(result["liveCheckout"], self.live)
        self.assertNotIn("source", result)
        self.assertEqual(set(result["systemWorkers"]), {"baseline", "candidate"})
        self.assertEqual(result["cacheUnion"], {"registry": result["registry"], "target": result["cache"]})
        contract = gate._object(result["workerEnvironment"], "worker environment")
        self.assertEqual(contract["baseEnvironmentSha256"], result["toolContext"]["environmentSha256"])
        metadata = gate._object(contract["metadata"], "worker metadata")
        self.assertEqual(metadata["KRR_PERF_ENVIRONMENT_SHA256"], "before-context-sha256")
        self.assertEqual(metadata["KRR_PERF_SOURCE_SNAPSHOT_PATH"], self.snapshot["path"])
        self.assertNotIn("accepted", result)

    def test_rejects_changed_checkout_and_invalid_origin_or_worker(self) -> None:
        for kwargs in ({"bad_candidate": True}, {"changed_checkout": True},
                       {"invalid_origin": True}, {"invalid_worker": True}):
            with self.subTest(kwargs=kwargs), self.assertRaises(ValueError):
                self.run_context(**kwargs)

    def test_live_checkout_calls_native_observer_and_rejects_wrong_root(self) -> None:
        subprocess.run(["git", "init", "-q", str(self.root)], check=True)
        output = {"schema": "krr-html-performance-live-source-observation-v1", "root": str(self.root)}
        result = subprocess.CompletedProcess([], 0, json.dumps(output).encode(), b"")
        with patch("html_production_inventory._measurement_command", return_value=result) as execute:
            self.assertEqual(producer._live_checkout(self.root, self.root / "logs"), output)
        self.assertEqual(execute.call_args.args[0], ["bun", "run",
            "scripts/html/native-live-source-observation.ts", "--root", str(self.root)])
        result.stdout = json.dumps({**output, "root": "/other"}).encode()
        with patch("html_production_inventory._measurement_command", return_value=result), \
             self.assertRaisesRegex(ValueError, "identity differs"):
            producer._live_checkout(self.root, self.root / "logs")
