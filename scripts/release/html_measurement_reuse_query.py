from __future__ import annotations

from unittest.mock import patch

import html_performance_source_reuse_cli as cli
import verify_html_performance_evidence as gate
from html_measurement_reuse_request_fixture import ReuseRequestFixture


class ReuseQueryTest(ReuseRequestFixture):
    def test_new_query_logs_are_fresh_and_below_request_parent(self) -> None:
        import produce_html_performance_evidence as producer

        with patch.object(producer, "_make_git_query") as factory:
            with cli._new_git_query(self.output.parent) as first:
                first_path = factory.call_args.args[0]
                with cli._new_git_query(self.output.parent) as second:
                    second_path = factory.call_args.args[0]
                    self.assertIs(first, factory.return_value)
                    self.assertIs(second, factory.return_value)
                    self.assertNotEqual(first_path, second_path)
                    self.assertEqual(first_path.parent, self.output.parent)
                    self.assertEqual(second_path.parent, self.output.parent)
                    self.assertTrue(first_path.is_dir() and second_path.is_dir())
        self.assertFalse(first_path.exists() or second_path.exists())

    def test_query_logs_are_removed_on_validation_failure_and_interrupt(self) -> None:
        for error in (ValueError("pin mismatch"), KeyboardInterrupt()):
            with self.subTest(error=type(error).__name__):
                with patch.object(gate, "verify_source_reuse", side_effect=error):
                    with self.assertRaises(type(error)):
                        cli.create_request(self.request, self.output, self.root)
                self.assertFalse(self.output.exists())
                self.assertEqual(list(self.tmp.glob("source-reuse-git-*")), [])

    def test_new_query_keeps_dynamic_and_unknown_commands_fresh(self) -> None:
        from types import SimpleNamespace


        with patch("html_production_git._measurement_command",
                          side_effect=[SimpleNamespace(stdout=f"{i}".encode()) for i in range(8)]) as execute:
            with cli._new_git_query(self.output.parent) as query:
                for argv in (("rev-parse", "HEAD"), ("status", "--porcelain"),
                             ("for-each-ref", "--format=%(refname)", "refs/replace/"),
                             ("show", "HEAD:Cargo.lock")):
                    self.assertNotEqual(query(self.root, argv, None, True),
                                        query(self.root, argv, None, True))
                self.assertEqual(execute.call_count, 8)
