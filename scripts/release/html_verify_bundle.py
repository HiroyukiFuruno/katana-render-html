from __future__ import annotations

import stat
from pathlib import Path

from html_verify_fields import JsonObject
from html_verify_file_identity import _logical_absolute_path
from html_verify_git import read_json
from html_verify_guard import digest, require, sha256
from html_verify_json_fields import _object, _objects, _text


class Bundle:
    # 絶対パスを含む元証跡は書き換えず、輸送索引だけでファイルを再配置する。
    def __init__(self, directory: Path) -> None:
        self.directory = directory.resolve()
        self.manifest = read_json(self.directory / "bundle.json")
        require(self.manifest["schema"] == "krr-html-performance-release-bundle-v1", "unsupported transport schema")
        self.files: dict[str, tuple[Path, str]] = {}
        self.relative_files: dict[str, tuple[Path, str, str]] = {}
        self._verified_payloads: dict[Path, tuple[int, int, int, int, int, int]] = {}
        used = set()
        for row in _objects(self.manifest["files"], "transport files"):
            original = _text(row["originalPath"], "original path")
            relative = Path(_text(row["relativePath"], "transport path"))
            path = (self.directory / relative).resolve()
            try:
                _logical_absolute_path(original, "original path")
            except ValueError as error:
                raise ValueError("duplicate/nonabsolute original path") from error
            require(original not in self.files, "duplicate/nonabsolute original path")
            require(not relative.is_absolute() and path.is_relative_to(self.directory) and path not in used, "invalid transport path")
            checksum = _text(row["sha256"], "transport SHA256")
            digest(checksum)
            self._verify_payload(path, checksum, "transport file hash mismatch")
            self.files[original] = (path, checksum)
            self.relative_files[relative.as_posix()] = (path, checksum, original)
            used.add(path)

    @staticmethod
    def _payload_stamp(path: Path) -> tuple[int, int, int, int, int, int]:
        info = path.lstat()
        return (info.st_dev, info.st_ino, info.st_mode, info.st_size, info.st_mtime_ns, info.st_ctime_ns)

    def _verify_payload(self, path: Path, checksum: str, message: str) -> None:
        try:
            before = self._payload_stamp(path)
            require(stat.S_ISREG(before[2]), message)
            if self._verified_payloads.get(path) == before:
                return
            require(sha256(path) == checksum and self._payload_stamp(path) == before, message)
        except OSError as error:
            raise ValueError(message) from error
        self._verified_payloads[path] = before

    def file(self, reference: object) -> Path:
        ref = _object(reference, "file reference")
        digest(ref["sha256"])
        path, recorded = self.files[_text(ref["path"], "file reference path")]
        require(recorded == ref["sha256"], "original pin mismatch")
        self._verify_payload(path, recorded, "original pin mismatch")
        return path

    def json(self, ref: object) -> JsonObject:
        return read_json(self.file(ref))

    def relative_reference(self, relative_path: str, checksum: str) -> JsonObject:
        digest(checksum)
        row = self.relative_files.get(relative_path)
        if row is None:
            raise ValueError("bundle-relative file pin mismatch")
        require(row[1] == checksum, "bundle-relative file pin mismatch")
        self._verify_payload(row[0], checksum, "bundle-relative file pin mismatch")
        return {"path": row[2], "sha256": checksum}
