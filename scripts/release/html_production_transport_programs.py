from __future__ import annotations

import hashlib
import os
import stat
import tempfile
from collections.abc import Iterator, Mapping, Sequence
from contextlib import contextmanager
from pathlib import Path

import verify_html_performance_evidence as gate
from html_production_pins import FilePin


def _program_transport_blobs(root: Path, head: str, records: gate.SourceRecords, *,
                             git_query: gate.GitQuery | None) -> tuple[dict[str, bytes], dict[str, str]]:
    from html_performance_source_reuse import _modes

    tree = gate._git_output(root, ("ls-tree", "-r", "-z", head), git_query=git_query)
    gate.require(isinstance(tree, bytes), "program transport Git tree differs")
    if not isinstance(tree, bytes):
        raise ValueError("program transport Git tree differs")
    modes = _modes(tree)
    rows: list[tuple[str, str]] = []
    for entry in tree.split(b"\0"):
        if entry:
            metadata, raw_path = entry.split(b"\t", 1)
            name = os.fsdecode(raw_path)
            if name in records:
                _, _, oid = metadata.decode("ascii").split()
                rows.append((name, oid))
    gate.require({name for name, _ in rows} == set(records), "program transport source membership differs")
    oids = tuple(oid for _, oid in rows)
    payload = gate._git_output(root, ("cat-file", "--batch"), git_query=git_query,
                               input_bytes="".join(oid + "\n" for oid in oids).encode())
    gate.require(isinstance(payload, bytes), "program transport Git batch differs")
    if not isinstance(payload, bytes):
        raise ValueError("program transport Git batch differs")
    identities = gate._committed_blob_records(payload, oids)
    result: dict[str, bytes] = {}
    offset = 0
    for (name, _), identity in zip(rows, identities, strict=True):
        gate.require(identity == records[name], "program transport Git blob differs")
        start = payload.index(b"\n", offset) + 1
        length = identity[1]
        result[name] = payload[start:start + length]
        offset = start + length + 1
    return result, {name: modes[name] for name in records}


def _program_storage_path(root: Path, name: str, item: tuple[str, int],
                          fixed: Mapping[str, tuple[str, int]]) -> Path:
    if name in fixed and fixed[name] == item:
        return root / name
    return root / "tmp/html-performance-programs" / item[0] / name


@contextmanager
def _program_transport_sources(
    output: Path, root: Path, checkout_sources: Sequence[tuple[str, gate.SourceRecords]],
    program_records: gate.SourceRecords, refs: list[FilePin], *, git_query: gate.GitQuery | None,
) -> Iterator[dict[str, Path]]:
    if not checkout_sources:
        yield {}
        return
    # bundleへ渡す物理パスだけを一時領域に置き、論理参照と封緘済みファイルを維持する。
    with tempfile.TemporaryDirectory(prefix="program-blobs-", dir=output) as directory:
        program_sources: dict[str, Path] = {}
        processed: dict[str, gate.SourceRecords] = {}
        for source_head, records in checkout_sources:
            if source_head in processed:
                gate.require(processed[source_head] == records, "program transport source records differ")
                continue
            processed[source_head] = records
            blobs, program_modes = _program_transport_blobs(root, source_head, records, git_query=git_query)
            gate.require(blobs.keys() == records.keys(), "program transport membership differs")
            for name, (checksum, size) in records.items():
                logical = _program_storage_path(root, name, (checksum, size), program_records)
                blob = blobs[name]
                gate.require(len(blob) == size and hashlib.sha256(blob).hexdigest() == checksum,
                             "program transport Git blob differs")
                physical = Path(directory) / checksum / name
                mode = 0o755 if program_modes[name] == "100755" else 0o644
                if not physical.exists():
                    physical.parent.mkdir(parents=True, exist_ok=True)
                    with physical.open("xb") as handle:
                        handle.write(blob)
                    os.chmod(physical, mode)
                gate.require(not physical.is_symlink() and gate.sha256(physical) == checksum
                             and stat.S_IMODE(physical.stat().st_mode) == mode,
                             "program transport source differs")
                previous = program_sources.setdefault(str(logical), physical)
                gate.require(gate.sha256(previous) == checksum, "program transport pin conflicts")
                refs.append({"path": str(logical), "sha256": checksum})
            del blobs
        yield program_sources
