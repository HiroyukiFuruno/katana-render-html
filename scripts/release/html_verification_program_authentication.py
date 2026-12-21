from __future__ import annotations

import subprocess
from collections.abc import Sequence
from pathlib import Path
from unittest.mock import patch

from html_verification_checkout import CheckoutFixture
from html_verification_context import JsonObject, gate


class ProgramAuthenticationTest(CheckoutFixture):
    def test_program_authentication_cache_does_not_cross_policy_modes(self) -> None:
        fixed: JsonObject = {"programSource": {"head": "a" * 40}}
        endpoint: JsonObject = {"liveCheckout": {"head": "b" * 40}}
        records = {"scripts/fixture.py": ("c" * 64, 1)}
        def authenticate(*_args: object, **kwargs: object) -> tuple[tuple[str, str, int], ...]:
            if kwargs.get("memory_policy_version") != "html-memory-v3":
                raise ValueError("legacy program differs")
            return (("scripts/fixture.py", "c" * 64, 1),)
        for modes in (("html-memory-v3", None), (None, "html-memory-v3")):
            def query(_root: Path, _args: Sequence[str], _input: bytes | None, _text: bool) -> str | bytes:
                raise AssertionError("mock authentication must own Git reads")
            with self.subTest(modes=modes), \
                 patch("html_verify_program_cache._v3_live_programs", return_value=records), \
                 patch("html_verify_program_cache._v3_authenticate_programs", side_effect=authenticate) as validator:
                for mode in modes:
                    if mode is None:
                        with self.assertRaisesRegex(ValueError, "legacy program differs"):
                            gate._v3_program_source(self.root, fixed, [endpoint], git_query=query)
                    else:
                        self.assertEqual(gate._v3_program_source(
                            self.root, fixed, [endpoint], git_query=query,
                            memory_policy_version=mode), records)
                self.assertEqual(gate._v3_program_source(
                    self.root, fixed, [endpoint], git_query=query,
                    memory_policy_version="html-memory-v3"), records)
                self.assertEqual(validator.call_count, 2)

    def test_program_authentication_cache_separates_v3_and_v4(self) -> None:
        fixed: JsonObject = {"programSource": {"head": "a" * 40}}
        endpoint: JsonObject = {"liveCheckout": {"head": "b" * 40}}
        records = {"scripts/fixture.py": ("c" * 64, 1)}
        def authenticate(*_args: object, **kwargs: object) -> tuple[tuple[str, str, int], ...]:
            if kwargs.get("memory_policy_version") != "html-memory-v4":
                raise ValueError("v3 endpoint differs")
            return (("scripts/fixture.py", "c" * 64, 1),)
        for modes in (("html-memory-v3", "html-memory-v4"), ("html-memory-v4", "html-memory-v3")):
            def query(_root: Path, _args: Sequence[str], _input: bytes | None, _text: bool) -> str | bytes:
                raise AssertionError("mock authentication must own Git reads")
            with self.subTest(modes=modes), \
                 patch("html_verify_program_cache._v3_live_programs", return_value=records), \
                 patch("html_verify_program_cache._v3_authenticate_programs", side_effect=authenticate) as validator:
                for mode in modes:
                    if mode == "html-memory-v3":
                        with self.assertRaisesRegex(ValueError, "v3 endpoint differs"):
                            gate._v3_program_source(self.root, fixed, [endpoint], git_query=query,
                                                    memory_policy_version=mode)
                    else:
                        self.assertEqual(gate._v3_program_source(
                            self.root, fixed, [endpoint], git_query=query, memory_policy_version=mode), records)
                self.assertEqual(gate._v3_program_source(
                    self.root, fixed, [endpoint], git_query=query, memory_policy_version="html-memory-v4"), records)
                self.assertEqual(validator.call_count, 2)

    def test_v3_program_history_accepts_reviewed_old_and_current_endpoints(self) -> None:
        repository = Path(__file__).resolve().parents[2]
        old_head = "b9cf37535ba374b62fee4e889f9c58f58f1ab8dc"
        historical_head = "5de8ddd363d28444e63b998b46c33324495f53bf"
        later_historical_head = "76fecb70be64b11341d5232d92a08a351b2f726a"
        reviewed_current_head = "7d8c4c0ed9bb6ea4fb0efe3f0ab232db40a9976c"
        names = ("html_performance_source_reuse.py", "html_performance_epoch_reuse.py",
                 "html_performance_host_load_validation.py", "html_performance_host_load_validation_test.py",
                 "produce_html_performance_evidence.py", "produce_html_performance_evidence_test.py",
                 "verify_html_performance_evidence.py", "verify_html_performance_evidence_test.py")
        paths = ["scripts/release/" + name for name in names]
        def write_revision(revision: str | None) -> None:
            for name in paths:
                source = (repository / name).read_bytes() if revision is None else subprocess.run(
                    ["git", "-C", str(repository), "show", revision + ":" + name],
                    check=True, capture_output=True).stdout
                destination = self.root / name
                destination.parent.mkdir(parents=True, exist_ok=True)
                destination.write_bytes(source)

        write_revision(old_head)
        fixed = self._program_checkout(self.root, "fixed epoch")
        write_revision(historical_head)
        historical = self._program_checkout(self.root, "historical endpoint")
        write_revision(later_historical_head)
        later_historical = self._program_checkout(self.root, "later historical endpoint")
        write_revision(reviewed_current_head)
        verifier = self.root / "scripts/release/verify_html_performance_evidence.py"
        verifier.write_bytes(self._historical_lock_verifier(repository))
        current = self._program_checkout(self.root, "reviewed current endpoint")
        expected = gate._v3_live_programs(self.root, fixed)
        result = gate._v3_program_source(self.root, {"programSource": fixed},
                                         [{"liveCheckout": historical}, {"liveCheckout": later_historical},
                                          {"liveCheckout": current}],
                                         git_query=None)
        self.assertEqual(result, expected)
        write_revision(None)
        verifier.write_bytes((repository / "scripts/release/verify_html_performance_evidence.py").read_bytes())
        unreviewed_current = self._program_checkout(self.root, "unreviewed v2 current endpoint")
        with self.assertRaisesRegex(ValueError, "live measurement program differs"):
            gate._v3_program_source(self.root, {"programSource": fixed},
                                    [{"liveCheckout": unreviewed_current}], git_query=None)
        verifier.write_bytes(verifier.read_bytes() + b"\n# unknown byte\n")
        altered = self._program_checkout(self.root, "unreviewed endpoint")
        with self.assertRaisesRegex(ValueError, "live measurement program differs"):
            gate._v3_program_source(self.root, {"programSource": fixed},
                                    [{"liveCheckout": historical}, {"liveCheckout": altered}],
                                    git_query=None)
