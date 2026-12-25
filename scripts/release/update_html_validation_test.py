from __future__ import annotations

import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

import update_html_validation as target


REVISION = "0123456789abcdef0123456789abcdef01234567"
OLD_REVISION = "fedcba9876543210fedcba9876543210fedcba98"
ACTION = b"yukiyukiyukihiro/katana-render-validation/.github/actions/publish-crates"


def package(revision: str = REVISION) -> bytes:
    return (
        b'{\n  "devDependencies": {\n'
        b'    "katana-render-validation": "github:yukiyukiyukihiro/katana-render-validation#'
        + revision.encode()
        + b'"\n  }\n}\n'
    )


def workflow(revision: str = OLD_REVISION) -> bytes:
    return (
        b"name: publish\n"
        b"jobs:\n  publish:\n    steps:\n"
        b"      - uses: actions/checkout@v4\n"
        b"      - uses: "
        + ACTION
        + b"@"
        + revision.encode()
        + b"\n"
        b"      - run: echo keep\n"
    )


class UpdateHtmlValidationTest(unittest.TestCase):
    def test_align_action_changes_only_the_owned_pin(self) -> None:
        original = workflow()
        updated = target.align_action(original, package(), REVISION)
        self.assertEqual(
            updated,
            original.replace(b"@" + OLD_REVISION.encode(), b"@" + REVISION.encode()),
        )
        self.assertEqual(updated.count(ACTION), 1)

    def test_only_revision_bytes_change_with_crlf_or_no_final_newline(self) -> None:
        for original in [workflow().replace(b"\n", b"\r\n"), workflow().rstrip()]:
            with self.subTest(original=original):
                result = target.align_action(original, package(), REVISION)
                self.assertEqual(result, original.replace(OLD_REVISION.encode(), REVISION.encode()))

    def test_update_is_idempotent_and_preserves_package(self) -> None:
        with TemporaryDirectory() as temporary:
            root = Path(temporary).resolve()
            workflow_path = root / ".github/workflows/publish-crates.yml"
            package_path = root / "package.json"
            workflow_path.parent.mkdir(parents=True)
            workflow_path.write_bytes(workflow())
            package_bytes = package()
            package_path.write_bytes(package_bytes)

            target.update(root, REVISION)
            first = workflow_path.read_bytes()
            self.assertEqual(package_path.read_bytes(), package_bytes)
            self.assertIn(b"@" + REVISION.encode(), first)

            with patch.object(Path, "write_bytes", autospec=True) as write_bytes:
                target.update(root, REVISION)
                write_bytes.assert_not_called()
            self.assertEqual(workflow_path.read_bytes(), first)

    def test_rejects_invalid_revision_or_ambiguous_configuration(self) -> None:
        invalid_revisions = ("", "A" * 40, "0" * 39, "0" * 41)
        for revision in invalid_revisions:
            with self.subTest(revision=revision), self.assertRaises(ValueError):
                target.align_action(workflow(), package(), revision)

        invalid_packages = (
            package().replace(b"github:yukiyukiyukihiro", b"github:OtherOrg"),
            package().replace(b"#" + REVISION.encode(), b"#main"),
            package(OLD_REVISION),
            package() + package(),
            package().replace(b'  "devDependencies"', b'  "devDependencies": {}, "devDependencies"'),
        )
        for value in invalid_packages:
            with self.subTest(package=value), self.assertRaises(ValueError):
                target.align_action(workflow(), value, REVISION)

        invalid_workflows = (
            workflow() + workflow(),
            workflow().replace(b"yukiyukiyukihiro/", b"OtherOrg/"),
            workflow().replace(b"- uses: " + ACTION, b"# - uses: " + ACTION),
            workflow().replace(OLD_REVISION.encode(), b"main"),
            workflow().replace(ACTION, ACTION + b"@" + OLD_REVISION.encode()),
            workflow().replace(ACTION + b"@", b"- uses: " + ACTION + b"@"),
            workflow().replace(ACTION + b"@", ACTION + b"@branch # "),
        )
        for value in invalid_workflows:
            with self.subTest(workflow=value), self.assertRaises(ValueError):
                target.align_action(value, package(), REVISION)


if __name__ == "__main__":
    unittest.main()
