from __future__ import annotations

import hashlib
import tempfile
import unittest
from collections.abc import Sequence
from pathlib import Path
from unittest.mock import patch

import html_performance_source_reuse as reuse
from html_performance_source_reuse import validate_reuse_source


class ArtifactReuseTest(unittest.TestCase):
    def test_artifact_candidate_requires_test_connections_and_rejects_worker_changes(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary).resolve()
            parent = reuse.TEST_PARENT
            test = reuse.TEST_ROOT + "svg_engine_text_layout_spacing_tests.rs"
            sources = {
                parent: '#[cfg(test)]\n#[path = "svg_engine_parser_boundary_tests.rs"]\nmod parser_boundary_tests;\n'
                        '#[cfg(test)]\n#[path = "svg_engine_filter_parser_model_tests.rs"]\nmod filter_parser_model_tests;\n',
                test: "old test",
                reuse.TEST_ROOT + "svg_engine_filter_parser_model_tests.rs": '#[path = "svg_engine_filter_parser_boundary_tests.rs"]\nmod parser_boundary_tests;',
                reuse.TEST_ROOT + "svg_engine_text_model_tests.rs": '#[path = "svg_engine_text_layout_matrix_tests.rs"]\nmod layout_matrix_tests;',
                reuse.TEST_ROOT + "svg_engine_text_layout_matrix_tests.rs": '#[path = "svg_engine_text_layout_spacing_tests.rs"]\nmod spacing_tests;',
                "crates/katana-render-runtime/vendor/svg-engine/usvg/tree/text.rs": '#[cfg(test)]\ncrate::svg_engine::owned_svg_model_tests!("../../../../src/svg_engine_text_model_tests.rs");',
                reuse.TEST_ROOT + "lib.rs": "root lib",
                "crates/katana-render-runtime/vendor/svg-engine/usvg/lib.rs": "usvg lib",
                "crates/katana-render-runtime/vendor/svg-engine/usvg/tree/mod.rs": "tree mod",
                "scripts/release/worker.py": "worker",
            }
            current = {**sources, parent: sources[parent] + reuse.TEST_LOGGER, test: "new test"}
            def record(value: str) -> tuple[str, int]:
                raw = value.encode()
                return hashlib.sha256(raw).hexdigest(), len(raw)
            for path, value in current.items():
                target = root / path
                target.parent.mkdir(parents=True, exist_ok=True)
                target.write_text(value)
            tree = b"".join(b"100644 blob abc\t" + path.encode() + b"\0" for path in current)
            def text(args: Sequence[str]) -> str:
                if args[0] == "show":
                    return sources[parent]
                return "old" if args[0] == "merge-base" else "new" if args[0] == "rev-parse" else ""
            old_records = {path: record(value) for path, value in sources.items()}
            current_records = {path: record(value) for path, value in current.items()}
            def validate(records: reuse.Records, allow: bool) -> reuse.SourceReuseContext:
                return validate_reuse_source(root, "old", records, old_records, text,
                                             lambda _args: tree, allow_test_changes=allow)
            anchor_paths = (set(sources) - {parent, test, "scripts/release/worker.py"})
            anchors = {path: record(sources[path])[0] for path in anchor_paths}
            with patch.object(reuse, "TEST_ANCHOR_SHA", anchors), \
                 patch.object(reuse, "TEST_PARENT_SHA", {record(sources[parent])[0]}):
                self.assertTrue(validate(current_records, True).artifact_equivalence)
                with self.assertRaises(ValueError):
                    validate(current_records, False)
                worker = root / "scripts/release/worker.py"
                worker.write_text("changed")
                changed = {**current_records, "scripts/release/worker.py": record("changed")}
                with self.assertRaises(ValueError):
                    validate(changed, True)
                worker.write_text("worker")
                for injected in ("production change", '/* #[cfg(test)] mod fake; */',
                                 'const FAKE: &str = "#[cfg(test)] mod fake;";'):
                    mutated = current[parent] + injected
                    (root / parent).write_text(mutated)
                    changed = {**current_records, parent: record(mutated)}
                    with self.subTest(injected=injected), self.assertRaises(ValueError):
                        validate(changed, True)
                (root / parent).write_text(current[parent])
                for forged in ("// " + sources[parent], sources[parent].replace("#[cfg(test)]\n", "")):
                    old_records[parent] = record(forged)
                    with self.subTest(forged=forged), self.assertRaises(ValueError):
                        validate(current_records, True)
