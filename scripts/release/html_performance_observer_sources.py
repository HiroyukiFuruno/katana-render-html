"""分割したCPU観測の入口、採取、試行照合のソース集合を固定する。"""
from __future__ import annotations

import hashlib
import json
from collections.abc import Mapping
from pathlib import Path

PRODUCER = "scripts/release/produce_html_performance_evidence.py"
HTML_OWNER_CPU_PRODUCER_SHA256 = "713f145b4780532f2f1124ac1a44d697aa9e46db209cba5fb8858fe6ee314efd"
# 採取と検証の157ファイルを、履歴と同じ相対パス・SHA・バイト数で照合する。
_REVIEWED_PROGRAM = "ac117c0fede58ec281659a05b85d4ad8ed3fedd57fccfc445ff27ed50c83c64f"
_ENTRIES = frozenset({
    PRODUCER,
    "scripts/release/verify_html_performance_evidence.py",
    "scripts/release/html_performance_inventory.py",
    "scripts/release/html_performance_worker_output.py",
    "scripts/release/html_performance_worker_pairs.py",
})
_COLLECTOR = "scripts/release/html_production_"
_VERIFIER = "scripts/release/html_verify_"


def _component(name: str) -> bool:
    return name in _ENTRIES or (
        name.startswith((_COLLECTOR, _VERIFIER)) and name.endswith(".py")
        and not name.endswith("_test.py")
    )


def observer_paths(root: Path) -> tuple[str, ...]:
    if not root.is_absolute() or root.resolve(strict=True) != root:
        raise ValueError("host-load source root differs")
    directory = root / "scripts/release"
    if directory.resolve(strict=True) != directory:
        raise ValueError("host-load source directory differs")
    return tuple(sorted(
        _ENTRIES | {p.relative_to(root).as_posix() for p in directory.iterdir()
                    if _component(p.relative_to(root).as_posix())}
    ))


def reviewed_program(records: Mapping[str, tuple[str, int]]) -> bool:
    components = sorted((key, *value) for key, value in records.items() if _component(key))
    encoded = json.dumps(components, separators=(",", ":")).encode("utf-8")
    return hashlib.sha256(encoded).hexdigest() == _REVIEWED_PROGRAM


def has_split_collector(records: Mapping[str, tuple[str, int]]) -> bool:
    return any(name.startswith(_COLLECTOR) and _component(name) for name in records)
