from __future__ import annotations

import hashlib
import json
import subprocess
import unittest
from pathlib import Path

import html_performance_source_reuse as reuse


class PublicationGateSourceReuseTest(unittest.TestCase):
    def test_workflow_hash_pair_matches_the_checked_in_pin_change(self) -> None:
        root = Path(__file__).resolve().parents[2]
        workflow = reuse.PUBLICATION_WORKFLOW

        def historical(revision: str) -> bytes:
            return subprocess.check_output([
                "git", "--no-replace-objects", "-C", str(root), "show", revision + ":" + workflow,
            ])

        # 過去の再利用許可は当時の2つの実ファイルに限定する。
        previous = historical(reuse.PUBLICATION_MEASURED_HEAD)
        current = historical("cf49b88a043086f2745f4b8430c863eb4a6940da")
        new = b"43869dc7503b3212cf2e4fb6a0dc77688b51cec3"
        old = b"2765ac952d87cb28230fb8e02e18b4899d649bcb"
        self.assertEqual(current.count(new), 1)
        self.assertEqual(previous, current.replace(new, old, 1))
        self.assertEqual(
            tuple(hashlib.sha256(data).hexdigest() for data in (previous, current)),
            reuse.PUBLICATION_SOURCE_HASHES[reuse.PUBLICATION_WORKFLOW],
        )

    def test_current_publication_and_validation_use_the_same_action(self) -> None:
        root = Path(__file__).resolve().parents[2]
        workflow = (root / reuse.PUBLICATION_WORKFLOW).read_bytes()
        deps = json.loads((root / "package.json").read_bytes())["devDependencies"]
        source = deps["katana-render-validation"]
        self.assertRegex(source, r"^github:yukiyukiyukihiro/katana-render-validation#[0-9a-f]{40}$")
        action = b"yukiyukiyukihiro/katana-render-validation/.github/actions/publish-crates@"
        revision = source.split("#")[1].encode("ascii")
        self.assertEqual(workflow.count(action), 1)
        self.assertIn(b"- uses: " + action + revision, [line.strip() for line in workflow.splitlines()])
        self.assertNotIn(
            hashlib.sha256(workflow).hexdigest(), reuse.PUBLICATION_SOURCE_HASHES[reuse.PUBLICATION_WORKFLOW],
        )

    def test_requires_the_exact_workflow_only_release_cohort(self) -> None:
        module = reuse.PUBLICATION_REUSE_MODULE
        body = Path(reuse.__file__).read_bytes()
        measured = {path: (pair[0], 10) for path, pair in reuse.PUBLICATION_SOURCE_HASHES.items()}
        measured[module] = (reuse.PUBLICATION_OLD_REUSE_MODULE_SHA, 10)
        current = {path: (pair[1], 10) for path, pair in reuse.PUBLICATION_SOURCE_HASHES.items()}
        current[module] = (hashlib.sha256(body).hexdigest(), len(body))
        modes = dict.fromkeys(measured, "100644")
        head = reuse.PUBLICATION_MEASURED_HEAD
        self.assertEqual(reuse._publication_gate_changes(head, current, measured, modes, modes), set(modes))
        for changed_path in (*modes, "src/renderer.rs"):
            with self.subTest(changed_path=changed_path):
                modified = {**current, changed_path: ("0" * 64, 10)}
                self.assertEqual(reuse._publication_gate_changes(head, modified, measured, modes, modes), set())
        executable = {**modes, reuse.PUBLICATION_WORKFLOW: "100755"}
        self.assertEqual(reuse._publication_gate_changes(head, current, measured, modes, executable), set())
        self.assertEqual(reuse._publication_gate_changes("0" * 40, current, measured, modes, modes), set())
