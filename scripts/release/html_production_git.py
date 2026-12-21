from __future__ import annotations

import io
import re
from collections.abc import Sequence
from functools import lru_cache
from pathlib import Path

import html_performance_transport_scratch as transport_scratch
import verify_html_performance_evidence as gate
from html_production_process import _measurement_command


def _make_git_query(log_directory: Path, *, scratch_root: Path) -> gate.GitQuery:
    def execute(root: Path, args: Sequence[str], input_bytes: bytes | None,
                text: bool, *, logs: Path = log_directory) -> str | bytes:
        completed = _measurement_command(["git", "--no-replace-objects", "-C", str(root), *args], role="tool-query",
                                         log_directory=logs, cwd=root, input_bytes=input_bytes)
        if text:
            with io.TextIOWrapper(io.BytesIO(completed.stdout)) as stream:
                return gate._text(stream.read(), "Git query stdout")
        return completed.stdout

    @lru_cache(maxsize=32)
    def cached_git_metadata(root_path: str, args: tuple[str, ...], text: bool) -> str | bytes:
        return execute(Path(root_path), args, None, text)

    stable_paths = frozenset({
        "scripts/release/html_performance_source_reuse.py",
        "scripts/release/html_performance_epoch_reuse.py",
        "scripts/release/html_performance_frozen_binary.py",
        "scripts/release/html_performance_host_load_validation.py",
        "scripts/release/html_performance_host_load_validation_test.py",
        "scripts/release/produce_html_performance_evidence.py",
        "scripts/release/produce_html_performance_evidence_test.py",
        "scripts/release/verify_html_performance_evidence.py",
        "scripts/release/verify_html_performance_evidence_test.py",
        "Cargo.lock",
        gate.HARNESS_ROOT + "Cargo.lock",
    })
    immutable_oid = r"(?:[0-9a-f]{40}|[0-9a-f]{64})"

    def query(root: Path, args: Sequence[str], input_bytes: bytes | None, text: bool) -> str | bytes:
        argv = tuple(args)
        stable_tree = (len(argv) == 4 and argv[:3] == ("ls-tree", "-r", "-z")
                       and re.fullmatch(immutable_oid, argv[3]) is not None)
        stable_commit = (len(argv) == 3 and argv[:2] == ("rev-parse", "--verify")
                         and re.fullmatch(immutable_oid + r"\^\{commit\}", argv[2]) is not None)
        stable_show = False
        if len(argv) == 2 and argv[0] == "show":
            oid, separator, path = argv[1].partition(":")
            stable_show = (separator == ":" and re.fullmatch(immutable_oid, oid) is not None
                           and path in stable_paths)
        if input_bytes is None and (stable_tree or stable_commit or stable_show):
            value = cached_git_metadata(str(root.resolve()), argv, text)
            size = len(value.encode("utf8")) if isinstance(value, str) else len(value)
            if size > 2 * 1024 * 1024:
                cached_git_metadata.cache_clear()
            return value
        object_ids = input_bytes[:-1].split(b"\n") if input_bytes and input_bytes.endswith(b"\n") else []
        stable_object_batch = bool(object_ids) and all(
            re.fullmatch(rb"(?:[0-9a-f]{40}|[0-9a-f]{64})", object_id) is not None
            for object_id in object_ids
        )
        if argv == ("cat-file", "--batch") and stable_object_batch and input_bytes is not None and not text:
            # Git blob列は照合用の中間データ。再検証にはソースのSHAと正式なソース証跡を使う。
            with transport_scratch.transport_workspace(scratch_root) as scratch:
                return execute(root.resolve(), argv, input_bytes, text, logs=scratch)
        return execute(root, args, input_bytes, text)

    return query
