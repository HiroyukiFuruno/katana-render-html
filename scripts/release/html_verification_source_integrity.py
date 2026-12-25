from __future__ import annotations

import hashlib
import subprocess
from pathlib import Path
from typing import cast
from unittest.mock import patch

import html_verify_current
from html_verification_context import JsonObject, gate
from html_verification_measurements import MeasurementFixture
from html_verification_objects import json_array_at, json_object


class SourceIntegrityTest(MeasurementFixture):
    def test_formal_catalog_dispatch_requires_exact84_and_catalog_binding(self) -> None:
        attempts: list[JsonObject] = [{"expected": f"attempt-{index}"} for index in range(84)]
        gate._require_catalog_attempt_set(attempts, {"catalogCondition": {"condition_id": "first"}})
        with self.assertRaisesRegex(ValueError, "all 84 catalog conditions"):
            gate._require_catalog_attempt_set(attempts[:-1], {"catalogCondition": {}})
        with self.assertRaisesRegex(ValueError, "catalog-bound current-source evidence"):
            gate._require_catalog_attempt_set(attempts, {})

    def test_injected_git_query_transports_real_fixture_queries(self) -> None:
        calls: list[tuple[tuple[str, ...], bytes | None, bool]] = []

        def query(root: Path, args: tuple[str, ...] | list[str], input_bytes: bytes | None,
                  text: bool) -> str | bytes:
            calls.append((tuple(args), input_bytes, text))
            command = ["git", "-C", str(root), *args]
            if input_bytes is None:
                output: object = subprocess.check_output(command, text=text)
            else:
                output = subprocess.check_output(command, input=input_bytes, text=text)
            if text and isinstance(output, str):
                return output
            if not text and isinstance(output, bytes):
                return output
            raise AssertionError("real Git query returned unexpected output type")

        self.assertEqual(gate._verify_legacy_diagnostic(self.bundle, self.root, git_query=query)["checks"], 60)
        self.assertTrue(any(args == ("cat-file", "--batch") and input_bytes is not None and not text
                            for args, input_bytes, text in calls))
        self.assertTrue(any(args == ("ls-tree", "-r", "-z", "HEAD") and not text
                            for args, _, text in calls))

    def test_absent_evidence_fails(self) -> None:
        with self.assertRaises(OSError):
            gate._verify_legacy_diagnostic(self.bundle / "absent", self.root)

    def test_only_one_viewport_fails(self) -> None:
        self.transport["attempts"] = json_array_at(self.transport, "attempts")[:1]
        self.save_transport()
        self.reject()

    def test_stale_head_fails(self) -> None:
        self.transport["head"] = "0" * 40
        self.save_transport()
        self.reject()

    def test_shared_source_checks_each_inventory_and_rejects_foreign_source(self) -> None:
        before = gate.read_json(self.bundle / "0/before.json")
        records = gate.current_source(self.root, before)
        shared = gate.SharedCurrentSource(self.root, self.head, records, Path(cast(str, before["root"])))
        self.assertEqual(html_verify_current._shared_current_source(self.root, before, shared), records)
        for field, replacement in (("head", "0" * 40), ("root", "relative"),
                                   ("trackedPaths", []), ("untrackedPaths", ["unknown"])):
            changed = dict(before)
            changed[field] = replacement
            with self.subTest(field=field), self.assertRaises(ValueError):
                html_verify_current._shared_current_source(self.root, changed, shared)
        changed = dict(before)
        changed["files"] = []
        with self.assertRaises(ValueError):
            html_verify_current._shared_current_source(self.root, changed, shared)
        with self.assertRaises(ValueError):
            html_verify_current._shared_current_source(self.root.parent, before, shared)

    def test_shared_source_does_not_skip_later_snapshot_validation(self) -> None:
        bundle = gate.Bundle(self.bundle)
        expected = bundle.json(gate._object(gate._objects(bundle.manifest["attempts"], "attempts")[0],
                                            "first attempt")["expected"])
        legacy_lock_sha = gate.sha256(self.root / gate.HARNESS_ROOT / "Cargo.lock")
        self.enterContext(patch("html_verify_contract.LOCK_SHA", legacy_lock_sha))
        for arm in json_object(expected["arms"]).values():
            json_object(arm)["lock_sha256"] = legacy_lock_sha
        pair = gate._object(expected["sourcePair"], "source pair")
        before = bundle.json(pair["before"])
        shared = gate.SharedCurrentSource(self.root, self.head, gate.current_source(self.root, before),
                                          Path(cast(str, before["root"])))
        gate.source_contract(bundle, self.root, expected, shared_source=shared)
        original = bundle.json
        snapshot_ref = pair["snapshot"]
        def changed_snapshot(reference: object) -> JsonObject:
            value = original(reference)
            return {**value, "digest": "0" * 64} if reference == snapshot_ref else value
        with patch.object(bundle, "json", side_effect=changed_snapshot), self.assertRaisesRegex(ValueError, "snapshot digest differs"):
            gate.source_contract(bundle, self.root, expected, shared_source=shared)

    def test_source_contract_requires_the_verified_owner_build_and_separate_historical_lock(self) -> None:
        bundle = gate.Bundle(self.bundle)
        expected = gate.read_json(self.expected_paths[0])
        pair = gate._object(expected["sourcePair"], "source pair")
        snapshot = gate._object(pair["snapshot"], "source snapshot")
        owner_sha = gate.sha256(self.root / gate.HARNESS_ROOT / "Cargo.lock")
        role = "fresh-history-source-active"
        historical = {"sourceSnapshotSha256": "b" * 64, "lockSha256": "c" * 64}
        candidate = {"head": self.head, "sourceSnapshotSha256": snapshot["sha256"], "lockSha256": owner_sha}
        expected["referenceParent"] = {"role": role, "armId": role, "referenceKind": "fresh-history-source",
                                       "recordId": "active", "originalArm": "candidate", "publishedSdk": False}
        arms: JsonObject = {
            "candidate": {"source_snapshot_sha256": snapshot["sha256"], "lock_sha256": owner_sha},
            role: {"source_snapshot_sha256": historical["sourceSnapshotSha256"],
                   "lock_sha256": historical["lockSha256"]},
        }
        expected["arms"] = arms
        with patch("html_verify_contract.LOCK_SHA", "0" * 64):
            valid = {"baseline": historical, "candidate": candidate}
            self.assertEqual(gate.source_contract(bundle, self.root, expected, validated_builds=valid)["head"], self.head)
            for key in ("head", "sourceSnapshotSha256", "lockSha256"):
                with self.subTest(candidate_field=key), self.assertRaisesRegex(ValueError, "harness lock differs"):
                    gate.source_contract(bundle, self.root, expected, validated_builds={
                        **valid, "candidate": {**candidate, key: "0" * 64},
                    })
            with self.assertRaisesRegex(ValueError, "harness lock differs"):
                gate.source_contract(bundle, self.root, expected, validated_builds=valid, allow_owner_lock=False)
            gate._object(arms[role], "historical arm")["lock_sha256"] = owner_sha
            with self.assertRaisesRegex(ValueError, "reference parent build provenance differs"):
                gate.source_contract(bundle, self.root, expected, validated_builds=valid)

    def test_current_source_change_and_untracked_extra_fail(self) -> None:
        (self.root / "source.rs").write_text("changed")
        self.reject()
        (self.root / "source.rs").write_text("fn main() {}\n")
        (self.root / "extra.rs").write_text("extra")
        self.reject()

    def test_self_consistent_dirty_inventory_cannot_bind_old_head(self) -> None:
        path = self.bundle / "0/before.json"
        before = gate.read_json(path)
        changed = b"fn main() { println!(\"dirty\"); }\n"
        (self.root / "source.rs").write_bytes(changed)
        row = next(r for r in before["files"] if r["path"].endswith("/source.rs"))
        row.update(sha256=hashlib.sha256(changed).hexdigest(), size=len(changed))
        with self.assertRaisesRegex(ValueError, "dirty or untracked"):
            gate.current_source(self.root, before)
        (self.root / "source.rs").write_text("fn main() {}\n")
        with self.assertRaisesRegex(ValueError, "committed HEAD blobs"):
            gate.current_source(self.root, before)

    def test_endpoint_false_fails(self) -> None:
        self.mutate_json(self.result_paths[0], lambda v: v.update(sourceBeforeEqualsEnd=False))
        self.reject()
