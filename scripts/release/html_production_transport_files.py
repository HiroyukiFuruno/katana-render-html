from __future__ import annotations

import os
import platform
import shutil
import stat
from collections.abc import Iterator, Mapping, Sequence
from concurrent.futures import ThreadPoolExecutor
from contextlib import contextmanager
from pathlib import Path

import html_performance_frozen_binary as binary_freeze
import verify_html_performance_evidence as gate
from html_production_encoding import write
from html_production_pins import FilePin, _pinned_file


def _clone_transport_file(source: Path, destination: Path, checksum: str) -> None:
    from reflink_copy import reflink_or_copy

    gate.require(source != destination and not destination.exists() and not destination.is_symlink(),
                 "transport destination already exists or is source")
    before = source.lstat()
    _pinned_file(source, checksum)
    reflink_or_copy(source, destination)
    after = source.lstat()
    target = destination.lstat()
    gate.require(binary_freeze.file_identity(before) == binary_freeze.file_identity(after)
                 and before.st_mode == after.st_mode,
                 "transport source identity changed")
    gate.require(stat.S_ISREG(target.st_mode) and (target.st_dev, target.st_ino) != (before.st_dev, before.st_ino)
                 and target.st_size == before.st_size and gate.sha256(destination) == checksum,
                 "transport clone identity differs")
    final = source.lstat()
    gate.require(binary_freeze.file_identity(before) == binary_freeze.file_identity(final)
                 and before.st_mode == final.st_mode,
                 "transport source changed during validation")


@contextmanager
def _transport_output_directory(bundle: Path) -> Iterator[None]:
    bundle.mkdir()
    owner = bundle.lstat()
    try:
        yield
    except BaseException as error:
        try:
            current = bundle.lstat()
            gate.require(stat.S_ISDIR(current.st_mode) and (current.st_dev, current.st_ino)
                         == (owner.st_dev, owner.st_ino), "incomplete transport directory ownership changed")
            shutil.rmtree(bundle)
        except FileNotFoundError:
            pass
        except (OSError, ValueError) as cleanup_error:
            error.add_note(f"Incomplete transport cleanup failed: {cleanup_error}")
        raise


def _copy_verified(item: tuple[Path, Path, str]) -> None:
    source, destination, checksum = item
    _clone_transport_file(source, destination, checksum)
    os.chmod(destination, stat.S_IMODE(source.stat().st_mode))


def _finish_large_copies(items: list[tuple[Path, Path, str]]) -> None:
    if not items:
        return
    workers = min(len(items), 4, max(1, (os.process_cpu_count() or 1) // 3))
    if workers == 1:
        for item in items:
            _copy_verified(item)
        return
    # 全スレッドを回収してから目録を確定する。失敗時も書き込み中の領域を回収しない。
    with ThreadPoolExecutor(max_workers=workers) as pool:
        for _ in pool.map(_copy_verified, items, buffersize=workers * 2):
            pass


def write_transport_bundle(bundle: Path, head: str, refs: Sequence[FilePin],
                           attempts: list[dict[str, FilePin]], *,
                           source_paths: Mapping[str, Path] | None = None,
                           staging: Path | None = None) -> dict[str, str]:
    transport_files: list[gate.JsonObject] = []
    relative_paths: dict[str, str] = {}
    transport: gate.JsonObject = {"schema": "krr-html-performance-release-bundle-v1", "head": head,
                                  "files": transport_files, "attempts": attempts}
    unique = {ref["path"]: ref for ref in refs}
    destination_root = bundle if staging is None else staging / "bundle"
    if staging is not None and (bundle.exists() or bundle.is_symlink()):
        raise FileExistsError(bundle)
    darwin = platform.system() == "Darwin"
    large: list[tuple[Path, Path, str]] = []
    with _transport_output_directory(destination_root):
        for index, ref in enumerate(unique.values()):
            original = (source_paths or {}).get(ref["path"], Path(ref["path"]))
            relative = f"payload/{index}/{original.name}"
            destination = destination_root / relative
            destination.parent.mkdir(parents=True)
            if darwin:
                item = (original, destination, ref["sha256"])
                if original.lstat().st_size > 1024 * 1024:
                    large.append(item)
                else:
                    _copy_verified(item)
            else:
                if source_paths is not None and ref["path"] in source_paths:
                    _pinned_file(original, ref["sha256"])
                shutil.copyfile(original, destination)
                os.chmod(destination, stat.S_IMODE(original.stat().st_mode))
            transport_files.append({"originalPath": ref["path"], "relativePath": relative,
                                    "sha256": ref["sha256"]})
            relative_paths[ref["path"]] = relative
        _finish_large_copies(large)
        write(destination_root / "bundle.json", transport)
        if staging is not None:
            if bundle.exists() or bundle.is_symlink():
                raise FileExistsError(bundle)
            destination_root.rename(bundle)
    return relative_paths
