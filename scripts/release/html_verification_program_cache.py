from __future__ import annotations

import subprocess
from collections.abc import Sequence
from pathlib import Path

from html_verification_checkout import CheckoutFixture
from html_verification_context import JsonObject, gate


class ProgramCacheTest(CheckoutFixture):
    def test_v3_program_cache_is_scoped_to_query_root_and_committed_identity(self) -> None:
        script = self.root / "scripts/release/worker.py"
        script.parent.mkdir(parents=True, exist_ok=True)
        script.write_text("worker\n")

        fixed_checkout = self._program_checkout(self.root, "program", mode_path=script)
        self.assertTrue(gate.git(self.root, "ls-tree", "HEAD", "--", str(script)).startswith("100644 blob "))
        fixed: JsonObject = {"programSource": fixed_checkout}
        endpoint: JsonObject = {"liveCheckout": fixed_checkout}
        calls: list[tuple[str, ...]] = []

        def query(root: Path, args: Sequence[str], input_bytes: bytes | None, text: bool) -> str | bytes:
            calls.append(tuple(args))
            output = subprocess.run(["git", "-C", str(root), *args], input=input_bytes,
                                    capture_output=True, check=True).stdout
            return output.decode() if text else output

        first = gate._v3_program_source(self.root, fixed, [endpoint], git_query=query)
        first_count = len(calls)
        self.assertGreater(first_count, 0)
        first.clear()
        second = gate._v3_program_source(self.root, fixed, [endpoint], git_query=query)
        self.assertTrue(second)
        self.assertEqual(len(calls), first_count)

        def second_query(root: Path, args: Sequence[str], input_bytes: bytes | None, text: bool) -> str | bytes:
            return query(root, args, input_bytes, text)

        gate._v3_program_source(self.root, fixed, [endpoint], git_query=second_query)
        self.assertGreater(len(calls), first_count)
        previous_count = len(calls)
        clone = Path(self.temp.name).resolve() / "other"
        subprocess.run(["git", "clone", "-q", str(self.root), str(clone)], check=True)
        clone_checkout = self._program_checkout(clone)
        gate._v3_program_source(clone, {"programSource": clone_checkout},
                                [{"liveCheckout": clone_checkout}], git_query=query)
        self.assertGreater(len(calls), previous_count)

        symbolic_branch = gate.git(self.root, "symbolic-ref", "--short", "HEAD").strip()
        self.assertTrue(symbolic_branch)

        def reject_symbolic_heads() -> None:
            for symbolic_head in ("HEAD", symbolic_branch):
                symbolic = {**fixed_checkout, "head": symbolic_head}
                before_count = len(calls)
                with self.subTest(symbolic_head=symbolic_head, position="fixed"):
                    with self.assertRaisesRegex(ValueError, "live checkout HEAD differs"):
                        gate._v3_program_source(self.root, {"programSource": symbolic}, [endpoint], git_query=query)
                with self.subTest(symbolic_head=symbolic_head, position="endpoint"):
                    with self.assertRaisesRegex(ValueError, "live checkout HEAD differs"):
                        gate._v3_program_source(self.root, fixed, [{"liveCheckout": symbolic}], git_query=query)
                self.assertEqual(len(calls), before_count)

        reject_symbolic_heads()
        script.write_text("different worker\n")
        changed_checkout = self._program_checkout(self.root, "different bytes")
        reject_symbolic_heads()
        with self.assertRaises(ValueError):
            gate._v3_program_source(self.root, fixed, [{"liveCheckout": changed_checkout}], git_query=query)
        script.write_text("worker\n")
        changed_checkout = self._program_checkout(self.root, "different mode", mode_path=script, executable=True)
        self.assertTrue(gate.git(self.root, "ls-tree", "HEAD", "--", str(script)).startswith("100755 blob "))
        with self.assertRaises(ValueError):
            gate._v3_program_source(self.root, fixed, [{"liveCheckout": changed_checkout}], git_query=query)
        (script.parent / "unknown.py").write_text("unknown\n")
        changed_checkout = self._program_checkout(self.root, "different membership", mode_path=script)
        with self.assertRaises(ValueError):
            gate._v3_program_source(self.root, fixed, [{"liveCheckout": changed_checkout}], git_query=query)

    def test_v3_cache_only_change_preserves_each_checkout_identity(self) -> None:
        repository = Path(__file__).resolve().parents[2]
        old = subprocess.run(
            ["git", "-C", str(repository), "show",
             "b9cf37535ba374b62fee4e889f9c58f58f1ab8dc:scripts/release/produce_html_performance_evidence.py"],
            check=True, capture_output=True, text=True,
        ).stdout
        lifecycle = ('    lifecycle = output.parent / f"{output.name}.lifecycle"\n'
                     '    gate.require(not lifecycle.exists(), "fresh measurement lifecycle output required")\n'
                     '    git_query = _make_git_query(lifecycle)\n')
        start = old.index("def produce(")
        prefix, body = old[:start], old[start:]
        self.assertEqual(body.count(lifecycle), 1)
        old_call = "resume_batch.resolve(), root, fixed_epoch=fixed_epoch,"
        self.assertEqual(body.count(old_call), 1)
        body = body.replace(lifecycle, "", 1).replace(
            old_call, "resume_batch.resolve(), root, fixed_epoch=fixed_epoch, git_query=git_query,", 1)
        anchor = "    if resume_batch is not None:\n"
        self.assertEqual(body.count(anchor), 1)
        current = prefix + body.replace(anchor, lifecycle + anchor, 1)
        script = self.root / "scripts/release/produce_html_performance_evidence.py"
        script.parent.mkdir(parents=True, exist_ok=True)

        script.write_text(old, encoding="utf8")
        previous = self._program_checkout(self.root, "old collector")
        script.write_text(current, encoding="utf8")
        live = self._program_checkout(self.root, "cache wiring")
        old_records = gate._v3_live_programs(self.root, previous)
        live_records = gate._v3_live_programs(self.root, live)
        name = "scripts/release/produce_html_performance_evidence.py"
        self.assertNotEqual(old_records[name], live_records[name])
        self.assertEqual(gate._v3_program_source(self.root, {"programSource": previous},
                         [{"liveCheckout": live}], git_query=None), old_records)
        self.assertEqual(gate._v3_live_programs(self.root, live)[name], live_records[name])

        script.write_text(current.replace("batch_deadline = _batch_deadline(",
                                          "batch_deadline = changed_deadline(", 1), encoding="utf8")
        changed = self._program_checkout(self.root, "changed policy")
        with self.assertRaises(ValueError):
            gate._v3_program_source(self.root, {"programSource": previous},
                                    [{"liveCheckout": changed}], git_query=None)
