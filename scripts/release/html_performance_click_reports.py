"""現在の操作記録を、計測時と移送後のそれぞれの保管場所から読み取る。"""

from __future__ import annotations

import hashlib
import json
from pathlib import Path

import verify_html_performance_evidence as gate


class ClickReports:
    def __init__(self, root: Path, reference: Path, transported: Path | None) -> None:
        self.root = root
        self.transported = None if transported == reference else transported
        self._paths: dict[str, tuple[Path, str]] | None = None

    def _inventory(self, reference: Path) -> dict[str, tuple[Path, str]]:
        # Bundle が照合済みの索引を1度だけ読む。数万件の全原本のハッシュは再計算しない。
        payload = reference.parent.parent
        gate.require(payload.name == "payload" and payload.resolve() == payload,
                     "click evidence outside the transport payload")
        bundle = gate.read_json(payload.parent / "bundle.json")
        gate.require(bundle.get("schema") == "krr-html-performance-release-bundle-v1",
                     "unsupported click transport")
        entries: dict[str, tuple[Path, str]] = {}
        for row in gate._objects(bundle["files"], "operation transport files"):
            original = gate._text(row["originalPath"], "original path")
            relative = Path(gate._text(row["relativePath"], "transport path"))
            gate.require(original not in entries and not relative.is_absolute() and ".." not in relative.parts,
                         "invalid click transport path")
            entries[original] = (payload.parent / relative, gate._text(row["sha256"], "transport digest"))
        gate.require(sum(path == reference for path, _ in entries.values()) == 1,
                     "transported reference missing or ambiguous")
        return entries

    def read(self, plan: gate.JsonObject) -> gate.JsonObject:
        name = gate._text(plan.get("operationEvidencePath"), "click report path")
        digest = gate._text(plan.get("operationEvidenceSha256"), "click report digest")
        gate.digest(digest)
        if self.transported is None:
            path = Path(name)
            parent = self.root / "tmp"
        else:
            if self._paths is None:
                self._paths = self._inventory(self.transported)
            gate.require(name in self._paths, "click evidence absent from bundle")
            path, expected = self._paths[name]
            gate.require(digest == expected, "transported click evidence digest differs")
            parent = self.transported.parent.parent
        gate.require(path.is_absolute() and path.is_relative_to(parent)
                     and path.resolve() == path and path.is_file(), "invalid click evidence path")
        raw = path.read_bytes()
        gate.require(hashlib.sha256(raw).hexdigest() == digest, "click evidence digest differs")
        return gate._object(json.loads(raw, object_pairs_hook=gate.unique_object), "click report")
