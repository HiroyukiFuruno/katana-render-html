from __future__ import annotations

from pathlib import Path

import html_performance_reference as reference_domain
from html_verify_fields import FileReader, JsonObject
from html_verify_file_identity import _logical_absolute_path
from html_verify_git import read_json
from html_verify_guard import digest, require, sha256
from html_verify_json_fields import _object, _objects, _text


class HistoricalBuildReader:
    """Resolve only references declared by the pinned historical bundle."""
    def __init__(self, reader: FileReader, manifest_ref: object, selection: reference_domain.ActiveReference) -> None:
        self.reader = reader
        manifest_path = reader.file(manifest_ref)
        require(sha256(manifest_path) == selection.bundle_manifest_sha256,
                "historical manifest pin differs")
        manifest = read_json(manifest_path)
        require(manifest.get("schema") == "krr-html-performance-release-bundle-v1"
                and manifest.get("head") == selection.source_head,
                "historical manifest identity differs")
        self.records: dict[str, str] = {}
        self.used: dict[str, str] = {}
        relative_paths: set[str] = set()
        for row in _objects(manifest.get("files"), "historical manifest files"):
            path = _text(row.get("originalPath"), "historical original path")
            _logical_absolute_path(path, "historical original path")
            relative = Path(_text(row.get("relativePath"), "historical transport path"))
            require(not relative.is_absolute() and ".." not in relative.parts
                    and relative.as_posix() not in relative_paths,
                    "historical transport path differs")
            relative_paths.add(relative.as_posix())
            checksum = _text(row.get("sha256"), "historical original SHA")
            digest(checksum)
            require(path not in self.records, "historical original path is duplicated")
            self.records[path] = checksum

    def file(self, reference: object) -> Path:
        pin = _object(reference, "historical file reference")
        path = _text(pin.get("path"), "historical file path")
        checksum = _text(pin.get("sha256"), "historical file SHA")
        require(self.records.get(path) == checksum, "historical file is not in the original bundle")
        physical = self.reader.file(pin)
        self.used[path] = checksum
        return physical

    def json(self, reference: object) -> JsonObject:
        return read_json(self.file(reference))
