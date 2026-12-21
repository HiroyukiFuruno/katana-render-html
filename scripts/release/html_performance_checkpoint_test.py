"""中断の判定と計測ループを通して、再開先が一つに定まることを確認する。"""
from __future__ import annotations

import json
import unittest
from collections.abc import Callable
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace
from typing import cast
from unittest.mock import patch

import html_production_collect_conditions as collector
from html_production_interruption import WorkerHostLoadExhausted
from html_production_preparation_contract import PlannedBatch
from html_production_worker_files import write_exclusive
from html_verify_fields import JsonObject
from html_verify_guard import sha256


def batch_at(root: Path) -> PlannedBatch:
    rows = [
        dict(fixture=root, plan_path=root, folder_name=name, condition_id=name,
             plan=dict(conditionId=name, evidenceBinarySha256="d" * 64),
             viewport=dict(width=620, height=480), operation_evidence={})
        for name in ("first", "next")
    ]
    planned = {
        row["folder_name"]: dict(viewport=row["viewport"], reportPins=[], fixture_sha256="f" * 64)
        for row in rows
    }
    selection = SimpleNamespace(
        batch_deadline=None, batch_mode=True, lifecycle={}, resumed_bundle=None,
        resumed_receipt=None, prior_partial=None, prior_partial_pin=None,
    )
    setup = SimpleNamespace(
        selection=selection, baseline=SimpleNamespace(lock=None),
        workspace=SimpleNamespace(build_inputs=SimpleNamespace(snapshot={})),
        request=SimpleNamespace(fixed_epoch=None, fixed_reference=True, output=root, root=root),
    )
    return cast(PlannedBatch, SimpleNamespace(
        setup=setup, inputs=SimpleNamespace(arms={}),
        artifacts=SimpleNamespace(binaries={}, builds={}),
        opening=SimpleNamespace(environment_sha="b" * 64),
        catalog=SimpleNamespace(measurement_rows=rows), schedule=SimpleNamespace(planned=planned),
    ))


class InterruptedBatchTest(unittest.TestCase):
    def check_checkpoint(self, first_empty: bool) -> None:
        calls: list[str] = []

        def interrupt(*, folder: Path, on_incomplete_pair: Callable[[JsonObject], None],
                      **kwargs: object) -> None:
            calls.append(folder.name)
            write_exclusive(folder / "attempt-1.json", {"sample": 2})
            if not first_empty or folder.name == "next":
                pin = write_exclusive(folder / "reports/candidate-0.prefix.json", {"samples": [0, 1]})
                on_incomplete_pair({"order": {"pair_index": 0}, "report": pin})
            raise WorkerHostLoadExhausted("CPU busy")

        with TemporaryDirectory() as work:
            root = Path(work).resolve()
            with patch.object(collector, "_collect_condition_worker_pairs", side_effect=interrupt):
                result = collector.collect_conditions(batch_at(root))
            self.assertIsInstance(result.batch_failure, WorkerHostLoadExhausted)
            self.assertEqual(calls, ["first", "next"] if first_empty else ["first"])
            self.assertEqual(result.host_load_skipped_ids, {"first"} if first_empty else set())
            self.assertEqual(len(result.completed.worker_attempt_pins), len(calls))
            if result.interrupted_condition is None:
                self.fail("中断条件が失われた")
            folder, _, _, manifest, prefix = result.interrupted_condition
            self.assertEqual(folder, root / calls[-1])
            path = Path(manifest["path"])
            self.assertEqual(sha256(path), manifest["sha256"])
            data = json.loads(path.read_bytes())
            self.assertEqual(data["condition_id"], calls[-1])
            self.assertEqual(data["order"], [])
            self.assertEqual(data["incompletePair"]["report"], prefix)
            self.assertEqual(len(list(root.glob("*/reports/partial-pair-manifest.json"))), 1)

    def test_first_incomplete_pair_seals_batch_immediately(self) -> None:
        self.check_checkpoint(False)

    def test_empty_attempts_allow_next_condition_to_save_progress(self) -> None:
        self.check_checkpoint(True)
