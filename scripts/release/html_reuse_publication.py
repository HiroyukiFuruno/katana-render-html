from __future__ import annotations

import hashlib
import unittest
from pathlib import Path

import html_performance_source_reuse as reuse


class PublicationGateSourceReuseTest(unittest.TestCase):
    def test_workflow_hash_pair_matches_the_checked_in_pin_change(self) -> None:
        workflow = Path(__file__).resolve().parents[2] / reuse.PUBLICATION_WORKFLOW
        current = workflow.read_bytes()
        new = b"43869dc7503b3212cf2e4fb6a0dc77688b51cec3"
        old = b"2765ac952d87cb28230fb8e02e18b4899d649bcb"
        self.assertEqual(current.count(new), 1)
        previous = current.replace(new, old, 1)
        self.assertEqual(
            tuple(hashlib.sha256(data).hexdigest() for data in (previous, current)),
            reuse.PUBLICATION_SOURCE_HASHES[reuse.PUBLICATION_WORKFLOW],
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
