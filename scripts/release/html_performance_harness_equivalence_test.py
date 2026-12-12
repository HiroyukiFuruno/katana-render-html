"""The historical harness accepts only the proven RSS extraction."""
from __future__ import annotations

import hashlib
import subprocess
import unittest
from pathlib import Path

import html_performance_harness_equivalence as equivalence


def harness_sources(revision: str) -> dict[str, bytes]:
    root = Path(__file__).resolve().parents[2]
    paths = subprocess.check_output(
        ["git", "--no-replace-objects", "ls-tree", "-r", "--name-only", revision,
         "--", equivalence.ROOT], cwd=root, text=True,
    ).splitlines()
    return {path: subprocess.check_output(
        ["git", "--no-replace-objects", "show", f"{revision}:{path}"], cwd=root,
    ) for path in paths}


class HarnessEquivalenceTest(unittest.TestCase):
    def setUp(self) -> None:
        git_root = Path(__file__).resolve().parents[2]

        def fixed_blob(path: str) -> bytes:
            return subprocess.check_output(
                ["git", "--no-replace-objects", "show",
                 "805d199265c015b515af11f3e5db640a59203d04:" + path],
                cwd=git_root,
            )

        old_main = ("mod provenance;\nuse provenance::{arm_name, hex_digest, provenance};\n"
                    + equivalence._CONSTANTS
                    + "fn phase() { let peak_rss_bytes = peak_rss_bytes()?; }\n"
                    + equivalence._FUNCTION + "\n")
        current_main = ("mod provenance;\nmod rss;\n"
                        "use provenance::{arm_name, hex_digest, provenance};\nuse rss::ProcessRss;\n"
                        "fn phase() { let peak_rss_bytes = ProcessRss::peak_bytes()?; }\n")
        rss = (equivalence._CONSTANTS + "\npub(crate) struct ProcessRss;\n\nimpl ProcessRss {\n"
               "    pub(crate) fn peak_bytes() -> Result<u64, Box<dyn std::error::Error>> {\n"
               "        /* WHY: 同じgetrusageのピークRSSを保ち、ABIとOSエラー処理は既存ライブラリへ委譲する。 */\n"
               "        let usage = nix::sys::resource::getrusage(nix::sys::resource::UsageWho::RUSAGE_SELF)?;\n"
               "        let value = u64::try_from(usage.max_rss())?;\n"
               "        Ok(value.saturating_mul(BYTES_PER_RSS_UNIT))\n    }\n}\n")
        manifest = b'[package]\nname = "krr-html-performance-harness"\nversion = "0.1.0"\n'
        new_manifest = (manifest + b'default-run = "krr-html-performance-harness"\n'
                        b'[[bin]]\nname = "diagram_resource_probe"\npath = "src/bin/diagram_resource_probe.rs"\n')
        other = equivalence.ROOT + "src/measurement.rs"
        self.old = {equivalence.MANIFEST: manifest, equivalence.MAIN: old_main.encode(), other: b"timing"}
        probe = fixed_blob(equivalence.PROBE)
        self.current = {equivalence.MANIFEST: new_manifest, equivalence.MAIN: current_main.encode(),
                        equivalence.RSS: rss.encode(), equivalence.PROBE: probe,
                        equivalence.PROBE_TEST: fixed_blob(equivalence.PROBE_TEST),
                        other: b"timing"}

    def verify(self) -> None:
        def records(files: dict[str, bytes]) -> dict[str, tuple[str, int]]:
            return {path: (hashlib.sha256(data).hexdigest(), len(data)) for path, data in files.items()}
        def read(revision: str, path: str) -> bytes:
            return (self.current if revision == "HEAD" else self.old)[path]
        equivalence.verify_harness_sources(records(self.old), records(self.current), "old", read)

    def test_only_rss_extraction_and_independent_diagnostic_are_accepted(self) -> None:
        self.verify()

    def test_historical_two_file_diagnostic_remains_accepted(self) -> None:
        del self.current[equivalence.PROBE_TEST]
        self.current[equivalence.PROBE] = subprocess.check_output(
            ["git", "--no-replace-objects", "show", "3ac29dd6:" + equivalence.PROBE],
            cwd=Path(__file__).resolve().parents[2],
        )
        self.verify()

    def test_pinned_history_accepts_only_the_reviewed_retention_addition(self) -> None:
        self.old = harness_sources("a6b21479")
        self.current = harness_sources("fe5b455bdc041a102b4eb9cc0d146380357efb33")
        self.verify()
        for path in ("src/main.rs", "src/retention.rs", "src/retention_tests.rs",
                     "src/measurement.rs", "src/operations.rs", "tests/cli_execution.rs",
                     "tests/cli_execution/retention_contract_tests.rs"):
            full = equivalence.ROOT + path
            with self.subTest(path=path):
                previous = self.current[full]
                self.current[full] += b"\n// unexpected\n"
                with self.assertRaises(ValueError):
                    self.verify()
                self.current[full] = previous
        main = equivalence.ROOT + "src/main.rs"
        previous = self.current[main]
        self.current[main] = previous.replace(b'.arg("--worker")', b'.arg("--workes")', 1)
        self.assertNotEqual(self.current[main], previous)
        with self.assertRaises(ValueError):
            self.verify()
        self.current[main] = previous
        removed = self.current.pop(equivalence.ROOT + "src/retention_tests.rs")
        with self.assertRaises(ValueError):
            self.verify()
        self.current[equivalence.ROOT + "src/retention_tests.rs"] = removed
        self.current[equivalence.ROOT + "src/unknown.rs"] = b"unexpected"
        with self.assertRaises(ValueError):
            self.verify()

    def test_pinned_history_accepts_only_the_reviewed_retention_diagnostic(self) -> None:
        self.old = harness_sources("a6b21479")
        self.current = harness_sources("e6f04044")
        self.verify()
        old_retention = harness_sources("fe5b455bdc041a102b4eb9cc0d146380357efb33")
        for path, unexpected in (
            (equivalence.MAIN, old_retention[equivalence.MAIN]),
            (equivalence.RETENTION, self.current[equivalence.RETENTION].replace(
                b"DIAGNOSTIC_CYCLES: usize = 100", b"DIAGNOSTIC_CYCLES: usize = 99")),
            (equivalence.RETENTION_TEST, old_retention[equivalence.RETENTION_TEST]),
        ):
            with self.subTest(path=path):
                previous = self.current[path]
                self.assertNotEqual(previous, unexpected)
                self.current[path] = unexpected
                with self.assertRaises(ValueError):
                    self.verify()
                self.current[path] = previous

    def test_reviewed_v026_coverage_delta_preserves_historical_measurement(self) -> None:
        self.old = harness_sources("a6b21479")
        self.current = harness_sources("e35fff83ca026e6d413fb9176517d048e12f6a9b")
        self.verify()
        for path in (*equivalence._COVERAGE_DELTA, equivalence.MAIN,
                     equivalence.RETENTION, equivalence.ROOT + "src/measurement.rs"):
            with self.subTest(path=path):
                previous = self.current[path]
                self.current[path] += b"\n// unexpected\n"
                with self.assertRaises(ValueError):
                    self.verify()
                self.current[path] = previous
        for path in equivalence._COVERAGE_DELTA:
            with self.subTest(baseline=path):
                previous = self.old[path]
                self.old[path] += b"\n// unexpected\n"
                with self.assertRaises(ValueError):
                    self.verify()
                self.old[path] = previous

    def test_changed_driver_settings_timing_rss_and_unknown_modules_are_rejected(self) -> None:
        mutations = {
            "cargo_feature": (equivalence.MANIFEST, b'\n[features]\nchanged = []\n'),
            "timing": (equivalence.MAIN, b'\nfn timing_changed() {}\n'),
            "rss": (equivalence.RSS, b'\nfn alternate_rss() {}\n'),
            "probe": (equivalence.PROBE, b'\nfn unexpected() {}\n'),
            "probe_test": (equivalence.PROBE_TEST, b'\nfn unexpected() {}\n'),
            "module": (equivalence.ROOT + "src/unknown.rs", b"mod unexpected;"),
        }
        for name, (path, suffix) in mutations.items():
            with self.subTest(name=name):
                previous = self.current.get(path)
                self.current[path] = (previous or b"") + suffix
                with self.assertRaises(ValueError):
                    self.verify()
                if previous is None:
                    del self.current[path]
                else:
                    self.current[path] = previous

    def test_missing_diagnostic_and_modified_default_target_are_rejected(self) -> None:
        probe = self.current.pop(equivalence.PROBE)
        with self.assertRaises(ValueError):
            self.verify()
        self.current[equivalence.PROBE] = probe
        self.current[equivalence.MANIFEST] = self.current[equivalence.MANIFEST].replace(
            b'default-run = "krr-html-performance-harness"', b'default-run = "diagram_resource_probe"')
        with self.assertRaises(ValueError):
            self.verify()

    def test_owner_manifest_rejects_staging_path_until_registry_binding(self) -> None:
        root = Path(__file__).resolve().parents[2]
        old = subprocess.check_output(
            ["git", "--no-replace-objects", "show", "805d199265c015b515af11f3e5db640a59203d04:" + equivalence.MANIFEST],
            cwd=root,
        )
        current = (root / equivalence.MANIFEST).read_bytes()
        owner_support = b'katana-render-support = { version = "=0.1.0", registry = "crates-io" }'
        support_start = current.index(b"katana-render-support =")
        support_end = current.index(b"\n", support_start)
        manifest = current[:support_start] + owner_support + current[support_end:]
        equivalence._owner_manifest_equivalent(old, manifest)
        wrong = manifest.replace(b'path = "../../../"', b'version = "=0.4.26"')
        with self.assertRaisesRegex(ValueError, "registry-bound"):
            equivalence._owner_manifest_equivalent(old, manifest.replace(owner_support, b'katana-render-support = { path = "../../support" }'))
        with self.assertRaisesRegex(ValueError, "measured source"):
            equivalence._owner_manifest_equivalent(old, wrong)

    def test_owner_main_accepts_only_mechanical_connection_rewrite(self) -> None:
        root = Path(__file__).resolve().parents[2]
        old = subprocess.check_output(
            ["git", "--no-replace-objects", "show", "805d199265c015b515af11f3e5db640a59203d04:" + equivalence.MAIN],
            cwd=root,
        )
        current = (root / equivalence.MAIN).read_bytes()
        equivalence._owner_main_equivalent(old, current)

    def test_owner_transition_preserves_original_probe_bytes(self) -> None:
        root = Path(__file__).resolve().parents[2]
        old_head = "a6b21479204f13feb41eeb3e668c97b0781ab7e0"
        fixed_head = "805d199265c015b515af11f3e5db640a59203d04"
        old = harness_sources(old_head)
        fixed = harness_sources(fixed_head)
        current = harness_sources("HEAD")
        for path in equivalence._OWNER_MOVED_FILES.values():
            fixed[path] = subprocess.check_output(
                ["git", "--no-replace-objects", "show", fixed_head + ":" + path], cwd=root
            )
        manifest = current[equivalence.MANIFEST]
        start = manifest.index(b"katana-render-support =")
        end = manifest.index(b"\n", start)
        current[equivalence.MANIFEST] = (
            manifest[:start]
            + b'katana-render-support = { version = "=0.1.0", registry = "crates-io" }'
            + manifest[end:]
        )
        snapshots = {old_head: old, fixed_head: fixed, "HEAD": current}

        def records(snapshot: dict[str, bytes]) -> equivalence.Records:
            return {path: (hashlib.sha256(data).hexdigest(), len(data)) for path, data in snapshot.items()}

        def read(revision: str, path: str) -> bytes:
            return snapshots[revision][path]

        equivalence.verify_owner_harness_sources(
            records(old), records(fixed), records(current), old_head, fixed_head, read
        )
        current[equivalence.PROBE_FRAME] += b"\n"
        with self.assertRaisesRegex(ValueError, "owner moved harness source differs"):
            equivalence.verify_owner_harness_sources(
                records(old), records(fixed), records(current), old_head, fixed_head, read
            )
