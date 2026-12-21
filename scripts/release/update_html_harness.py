"""Refresh the measurement manifest from the HTML product's latest resolution."""
from __future__ import annotations

import re
import tomllib
from pathlib import Path

from html_performance_product_dependencies import ProductDependencies

_SECTIONS = ("dependencies", "dev-dependencies")


def product_versions(lock: bytes) -> dict[str, str]:
    selected = ProductDependencies(lock)
    names = [key[0] for key in selected.direct]
    return {name: version for name, version, _ in selected.direct if names.count(name) == 1}


def align_manifest(source: str, versions: dict[str, str]) -> str:
    original = tomllib.loads(source)
    expected = tomllib.loads(source)
    updated = source
    for section in _SECTIONS:
        for name, spec in original[section].items():
            # baselineは過去の比較対象、candidateはローカルの製品なので依存更新の対象外。
            if name in {"baseline", "candidate"}:
                continue
            version = versions.get(name)
            if not version or not re.fullmatch(r"\d+\.\d+\.\d+", version):
                raise ValueError(f"missing or ambiguous stable product dependency: {name}")
            if isinstance(spec, dict):
                expected[section][name]["version"] = version
            else:
                expected[section][name] = version
            pattern = rf'^({re.escape(name)}\s*=\s*(?:\{{\s*version\s*=\s*)?")[^"]+"'
            updated, count = re.subn(pattern, rf'\g<1>{version}"', updated, flags=re.MULTILINE)
            if count != 1:
                raise ValueError(f"unexpected measurement dependency declaration: {name}")
    if tomllib.loads(updated) != expected:
        raise ValueError("measurement settings changed during update")
    return updated


if __name__ == "__main__":
    root = Path(__file__).resolve().parents[2]
    path = root / "scripts/html/performance-harness/Cargo.toml"
    before = path.read_text(encoding="utf-8")
    after = align_manifest(before, product_versions((root / "Cargo.lock").read_bytes()))
    if before != after:
        path.write_text(after, encoding="utf-8")
