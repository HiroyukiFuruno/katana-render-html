"""Materialize and verify an immutable Git source tree."""
from __future__ import annotations

import hashlib
import os
import stat
from pathlib import Path, PurePosixPath

import verify_html_performance_evidence as gate


def _tree(root: Path, revision: str, git_query: gate.GitQuery | None) -> list[tuple[str, str, int]]:
    raw = gate._git_output(root, ("ls-tree", "-r", "-z", revision), git_query=git_query)
    if not isinstance(raw, bytes):
        raise ValueError("source tree must be binary")
    rows: list[tuple[str, str, int]] = []
    seen: set[str] = set()
    for entry in raw.split(b"\0"):
        if not entry:
            continue
        metadata, raw_name = entry.split(b"\t", 1)
        mode, kind, oid = metadata.decode("ascii").split()
        name = os.fsdecode(raw_name)
        path = PurePosixPath(name)
        gate.require(kind == "blob" and mode in {"100644", "100755"}
                     and not path.is_absolute() and bool(path.parts)
                     and all(part not in {".", "..", ".git"} for part in path.parts)
                     and str(path) == name and name not in seen,
                     "unsupported historical source entry")
        seen.add(name)
        rows.append((name, oid, int(mode[-3:], 8)))
    gate.require(bool(rows), "historical source tree is empty")
    return rows


def write_verified_tree(root: Path, destination: Path, revision: str,
                        rows: list[tuple[str, str, int]], *,
                        git_query: gate.GitQuery | None = None) -> gate.SourceRecords:
    payload = gate._git_output(root, ("cat-file", "--batch"), git_query=git_query,
                               input_bytes="".join(oid + "\n" for _, oid, _ in rows).encode())
    if not isinstance(payload, bytes):
        raise ValueError("source blobs must be binary")
    destination.mkdir(mode=0o700)
    records: gate.SourceRecords = {}
    offset = 0
    for name, oid, mode in rows:
        end = payload.index(b"\n", offset)
        actual_oid, kind, raw_size = payload[offset:end].decode("ascii").split()
        size = int(raw_size)
        start = end + 1
        data = payload[start:start + size]
        gate.require(actual_oid == oid and kind == "blob" and len(data) == size
                     and payload[start + size:start + size + 1] == b"\n"
                     and not data.startswith(b"version https://git-lfs.github.com/spec/v1\n"),
                     "historical blob differs or requires Git LFS")
        path = destination.joinpath(*PurePosixPath(name).parts)
        path.parent.mkdir(parents=True, exist_ok=True)
        with path.open("xb") as stream:
            stream.write(data)
        path.chmod(mode)
        gate.require(stat.S_ISREG(path.lstat().st_mode) and not path.is_symlink()
                     and stat.S_IMODE(path.lstat().st_mode) == mode,
                     "historical source mode differs")
        checksum = hashlib.sha256(data).hexdigest()
        gate.require(gate.sha256(path) == checksum, "historical source bytes differ")
        records[name] = (checksum, size)
        offset = start + size + 1
    gate.require(offset == len(payload) and records == gate.committed_records(root, revision, git_query=git_query),
                 "historical source inventory differs")
    verify_materialized(root, destination, revision, git_query=git_query)
    return records


def verify_materialized(root: Path, destination: Path, revision: str, *,
                        git_query: gate.GitQuery | None = None) -> gate.SourceRecords:
    rows = _tree(root, revision, git_query)
    expected = gate.committed_records(root, revision, git_query=git_query)
    gate.require(destination.is_dir() and not destination.is_symlink(), "historical source root differs")
    files: set[str] = set()
    folders: set[str] = set()
    expected_folders = {parent.as_posix() for name in expected
                        for parent in PurePosixPath(name).parents if parent.as_posix() != "."}
    for current, directories, names in os.walk(destination, followlinks=False):
        folder = Path(current)
        for name in directories:
            child = folder / name
            gate.require(not child.is_symlink(), "historical source directory is a symlink")
            folders.add(child.relative_to(destination).as_posix())
        files.update((folder / name).relative_to(destination).as_posix() for name in names)
    gate.require(files == set(expected) == {name for name, _, _ in rows} and folders == expected_folders,
                 "historical source file inventory differs")
    for name, _, mode in rows:
        path = destination.joinpath(*PurePosixPath(name).parts)
        info = path.lstat()
        gate.require(stat.S_ISREG(info.st_mode) and stat.S_IMODE(info.st_mode) == mode
                     and (gate.sha256(path), info.st_size) == expected[name],
                     "historical source file differs")
    return expected
