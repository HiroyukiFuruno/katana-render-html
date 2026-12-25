from __future__ import annotations

import io
import sys
import tempfile
from pathlib import Path
from unittest.mock import patch

import produce_html_performance_evidence as producer
from html_measurement_fixture_catalog import CatalogFixture


class CliLocksTest(CatalogFixture):
    def test_full_cli_holds_canonical_locks_during_production(self) -> None:
        for diagnostic in (False, True):
            with self.subTest(diagnostic_only=diagnostic), \
                 tempfile.TemporaryDirectory() as temporary:
                root = Path(temporary).resolve()
                output = root / "tmp/evidence"
                capacity = root / "capacity.json"
                manifest = root / "catalog-stage90-captures.json"

                def assert_lock_is_held(*_args: object, _root: Path = root,
                                         **_kwargs: object) -> None:
                    with self.assertRaisesRegex(RuntimeError, "another local review is active"):
                        with producer.candidate_build_locks(_root):
                            self.fail("full producer entered without the canonical lock")

                argv = [
                    "produce_html_performance_evidence.py", "--repo", str(root),
                    "--output", str(output), "--capacity-binding", str(capacity),
                    "--capacity-binding-sha256", "e" * 64, "--catalog-plan", str(manifest),
                ]
                if diagnostic:
                    argv.append("--diagnostic-only")
                with patch.object(sys, "argv", argv), \
                     patch("html_production_cli.produce", side_effect=assert_lock_is_held):
                    producer.main()

    def test_candidate_build_cli_forwards_pinned_capacity_without_catalog(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary).resolve()
            output = root / "tmp/candidate-build"
            capacity = root / "capacity.json"
            with patch.object(sys, "argv", [
                "produce_html_performance_evidence.py", "--repo", str(root),
                "--output", str(output), "--capacity-binding", str(capacity),
                "--capacity-binding-sha256", "c" * 64, "--candidate-build-only",
            ]), patch.object(sys, "stdout", io.StringIO()), \
                 patch("html_production_cli.produce_candidate_build_proof",
                              return_value={"buildProofValidated": True}) as run:
                producer.main()
            run.assert_called_once_with(root, output, capacity, "c" * 64)

    def test_candidate_build_cli_rejects_existing_review_lock(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary).resolve()
            with producer.candidate_build_locks(root):
                with self.assertRaisesRegex(RuntimeError, "another local review is active"):
                    with producer.candidate_build_locks(root):
                        self.fail("competing candidate producer entered its critical section")
