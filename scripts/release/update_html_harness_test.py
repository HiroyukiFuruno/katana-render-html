"""Check product updates without changing the original baseline or driver features."""
from __future__ import annotations

import tomllib
import unittest
from pathlib import Path

from update_html_harness import align_manifest, product_versions

_ROOT = Path(__file__).resolve().parents[2]
_MANIFEST = _ROOT / "scripts/html/performance-harness/Cargo.toml"


class MeasurementManifestTest(unittest.TestCase):
    def test_only_release_requirements_move_with_the_product(self) -> None:
        original = _MANIFEST.read_text(encoding="utf-8")
        versions = product_versions((_ROOT / "Cargo.lock").read_bytes())
        versions["nix"] = "1.0.1"
        updated = align_manifest(original, versions)
        self.assertEqual(align_manifest(updated, versions), updated)
        current = tomllib.loads(updated)
        prior = tomllib.loads(original)
        for section in ("dependencies", "dev-dependencies"):
            for name, old in prior[section].items():
                new = current[section][name]
                if name in {"baseline", "candidate"}:
                    self.assertEqual(old, new)
                elif isinstance(old, dict):
                    self.assertEqual(new, {**old, "version": versions[name]})
                else:
                    self.assertEqual(new, versions[name])
        for key in ("package", "workspace", "profile", "features"):
            self.assertEqual(current[key], prior[key])

    def test_unresolved_or_preview_release_is_rejected(self) -> None:
        manifest = _MANIFEST.read_text(encoding="utf-8")
        versions = product_versions((_ROOT / "Cargo.lock").read_bytes())
        for bad in ("", "0.33.0-alpha.1", "=0.32.0"):
            with self.subTest(bad=bad), self.assertRaises(ValueError):
                align_manifest(manifest, {**versions, "nix": bad})
