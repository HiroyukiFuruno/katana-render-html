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
from html_production_completed import CompletedConditions
from html_production_interruption import BatchBudgetExhausted, WorkerHostLoadExhausted
from html_production_preparation_contract import PlannedBatch
from html_production_worker_files import write_exclusive
from html_verify_fields import JsonObject
from html_verify_guard import sha256


def batch_at(root: Path) -> PlannedBatch:
    rows = [
        {"fixture": root, "plan_path": root, "folder_name": name, "condition_id": name,
         "plan": {"conditionId": name, "evidenceBinarySha256": "d" * 64},
         "viewport": {"width": 620, "height": 480}, "operation_evidence": {}}
        for name in ("first", "next")
    ]
    planned = {
        row["folder_name"]: {"viewport": row["viewport"], "reportPins": [], "fixture_sha256": "f" * 64}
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


class CatalogClockTest(unittest.TestCase):
    def run_clock(self, *, filtered: bool = False, ci: bool = False,
                  stall_at: float | None = None, resume_partial: bool = False) -> int:
        clock = 0.0

        def sample(**options: object) -> None:
            nonlocal clock
            # 先行観測を利用できない場合でも完走できるかを検査する。
            clock += 50.0

        def save(*, completed: CompletedConditions, batch_deadline: float = 3600.0,
                 **options: object) -> BaseException | None:
            nonlocal clock
            if clock >= batch_deadline:
                return BatchBudgetExhausted()
            completed.checkpoint_pins.append({"path": "checkpoint", "sha256": "0" * 64})
            if stall_at is not None and len(completed.checkpoint_pins) == 28:
                clock = stall_at
            return None

        with TemporaryDirectory() as work:
            batch = cast(SimpleNamespace, batch_at(Path(work).resolve()))
            rows = batch.catalog.measurement_rows
            template = rows[0]
            resumed = ["previous"] if ci or resume_partial else []
            ids = [str(i) for i in range(84 - len(resumed))]
            rows[:] = [dict(template, folder_name=name, condition_id=name) for name in ids]
            batch.schedule.planned = dict.fromkeys(ids, batch.schedule.planned["first"])
            batch.setup.selection.batch_deadline = 3600.0
            batch.setup.selection.selected_ids = ids
            batch.setup.selection.resumed_ids = resumed
            if resume_partial:
                batch.setup.selection.prior_partial = {"conditionId": ids[0]}
                batch.setup.selection.resumed_bundle = object()
                batch.setup.selection.resumed_receipt = {}
            batch.setup.request.max_conditions = 84 if filtered else None
            batch.setup.request.condition_ids = None
            with (patch.dict("os.environ", GITHUB_ACTIONS="true" if ci else "false"),
                  patch("html_production_budget.time.monotonic", side_effect=lambda: clock),
                  patch.object(collector, "_resume_partial_worker_pairs", return_value=({}, None)),
                  patch.object(collector, "_collect_condition_worker_pairs", side_effect=sample),
                  patch.object(collector, "record_condition", side_effect=save)):
                result = collector.collect_conditions(cast(PlannedBatch, batch))
            if result.batch_failure:
                self.assertIsInstance(result.batch_failure, BatchBudgetExhausted)
            return len(result.completed.checkpoint_pins)

    def test_full_local_catalog_finishes_with_mandatory_observation_windows(self) -> None:
        self.assertEqual(self.run_clock(), 84)

    def test_stalled_collection_does_not_earn_time_for_the_remaining_catalog(self) -> None:
        self.assertEqual(self.run_clock(stall_at=3625.0), 28)

    def test_interrupted_first_condition_does_not_count_as_25_new_samples(self) -> None:
        self.assertEqual(self.run_clock(stall_at=3600.0, resume_partial=True), 28)
        self.assertEqual(self.run_clock(resume_partial=True), 83)

    def test_explicit_selection_and_ci_keep_their_original_limits(self) -> None:
        self.assertEqual(self.run_clock(filtered=True), 71)
        self.assertEqual(self.run_clock(ci=True), 71)
