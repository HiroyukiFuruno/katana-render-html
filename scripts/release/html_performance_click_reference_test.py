"""固定基準を更新せず、計測時と移送後に同じ操作を照合する。"""

from __future__ import annotations

import hashlib
import json
from pathlib import Path
import tempfile
import unittest

from html_performance_click_identity import click_digest
from html_performance_click_identity_test import documents
from html_performance_click_reference import ClickCondition, bind_conditions, matches_operation
from html_performance_click_reports import ClickReports
from html_performance_frozen_projection import REFERENCE_PATH, REFERENCE_SHA256
import html_performance_frozen_reference as frozen
import verify_html_performance_evidence as gate


class ClickReferenceTest(unittest.TestCase):
    def setUp(self) -> None:
        owner = tempfile.TemporaryDirectory()
        self.addCleanup(owner.cleanup)
        self.root = Path(owner.name).resolve()
        self.original = self.root / "tmp" / "observed.json"
        self.original.parent.mkdir()
        self.reference = self.root / "reference.json"
        self.reports = ClickReports(self.root, self.reference, self.reference)
        self.plan, self.raw = documents("navigation-pointer-click")
        self.bound = self.write_report(self.raw)

    def write_report(self, raw: gate.JsonObject) -> gate.JsonObject:
        self.original.write_text(json.dumps(raw))
        return {**self.plan, "operationEvidencePath": str(self.original),
                "operationEvidenceSha256": gate.sha256(self.original)}

    def test_click_reference_stores_only_plan_and_behavior_digests(self) -> None:
        # 版ごとの座標は実行時に求める。基準を再生成しても座標表を持ち込まない。
        path = Path(__file__).resolve().parents[2] / "docs/performance/html-performance-click-reference.json"
        master = gate.read_json(path)
        self.assertEqual(set(master), {"schema", "referenceSha256", "conditions"})
        conditions = gate._object(master["conditions"], "reference conditions")
        self.assertEqual(len(conditions), 18)
        for name, value in conditions.items():
            with self.subTest(condition=name):
                record = gate._object(value, "reference record")
                self.assertEqual(set(record), {"planSha256", "behaviorSha256"})
                for digest in record.values():
                    self.assertRegex(gate._text(digest, "digest"), r"^[0-9a-f]{64}$")

    def test_only_reviewed_conditions_use_observed_clicks(self) -> None:
        path = Path(__file__).resolve().parents[2] / REFERENCE_PATH
        self.assertEqual(gate.sha256(path), REFERENCE_SHA256)
        rows = gate._object(gate.read_json(path)["conditions"], "reference")
        updated = bind_conditions(rows, REFERENCE_SHA256, self.reports)
        self.assertEqual(sum(isinstance(v, ClickCondition) for v in updated.values()), 18)
        self.assertEqual(updated, rows)
        self.assertIs(bind_conditions(rows, "a" * 64, self.reports), rows)
        key = next(k for k, v in updated.items() if isinstance(v, ClickCondition))
        changed = {**gate._object(rows[key], "row"), "operationPlanSha256": "0" * 64}
        with self.assertRaisesRegex(ValueError, "match frozen operation"):
            bind_conditions({**rows, key: changed}, REFERENCE_SHA256, self.reports)
        with self.assertRaisesRegex(ValueError, "scope"):
            bind_conditions({}, REFERENCE_SHA256, self.reports)

    def test_only_the_authorized_row_allows_a_changed_position(self) -> None:
        old, report = documents("navigation-pointer-click", 24, 32)
        plain: gate.JsonObject = {"operationIdentitySha256": frozen.operation_identity(old)}
        moved = ClickCondition(plain, self.reports, click_digest(old, report))
        self.assertFalse(matches_operation(plain, self.bound))
        self.assertTrue(matches_operation(moved, self.bound))
        self.assertFalse(matches_operation(moved, {**self.bound, "targetSelector": "#else"}))
        other = self.write_report({**self.raw, "state": "different"})
        self.assertFalse(matches_operation(moved, other))
        with self.assertRaisesRegex(ValueError, "digest differs"):
            matches_operation(moved, self.bound)

    def test_archived_proof_uses_only_its_own_authenticated_files(self) -> None:
        payload = self.root / "bundle" / "payload"
        reference = payload / "1" / "reference.json"
        observation = payload / "2" / "observed.json"
        rows = []
        for local, original, data in (
            (reference, self.reference, b"{}"),
            (observation, self.original, self.original.read_bytes()),
        ):
            local.parent.mkdir(parents=True)
            local.write_bytes(data)
            rows.append({"relativePath": str(local.relative_to(payload.parent)),
                         "originalPath": str(original), "sha256": hashlib.sha256(data).hexdigest()})
        manifest = payload.parent / "bundle.json"
        manifest.write_text(json.dumps({
            "schema": "krr-html-performance-release-bundle-v1", "files": rows,
        }))
        stored = gate.Bundle(payload.parent)
        reports = ClickReports(self.root, self.reference,
                               stored.file({"path": str(self.reference), "sha256": gate.sha256(reference)}))
        self.original.unlink()
        self.assertEqual(reports.read(self.bound), self.raw)
        with self.assertRaisesRegex(ValueError, "absent"):
            reports.read({**self.bound, "operationEvidencePath": "/unlisted"})
        with self.assertRaisesRegex(ValueError, "digest differs"):
            reports.read({**self.bound, "operationEvidenceSha256": "0" * 64})
        observation.write_bytes(b"{}")
        with self.assertRaisesRegex(ValueError, "digest differs"):
            reports.read(self.bound)
        manifest.write_text(json.dumps({
            "schema": "krr-html-performance-release-bundle-v1", "files": [*rows, rows[0]],
        }))
        with self.assertRaisesRegex(ValueError, "transport path"):
            ClickReports(self.root, self.reference, reference).read(self.bound)
