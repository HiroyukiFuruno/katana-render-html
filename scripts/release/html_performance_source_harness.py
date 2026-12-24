"""Verify historical measurement sources and dependencies across the HTML split."""
from __future__ import annotations

import subprocess
import tomllib
from pathlib import Path

import html_performance_reference as reference
import verify_html_performance_evidence as gate
from html_performance_harness_dependency_closure import verify_harness_closure, verify_split_harness_closure
from html_performance_harness_equivalence import verify_harness_sources
from html_performance_owner_equivalence import verify_owner_harness_sources
from html_performance_owner_lock import committed_product_lock
from html_performance_source_tree import _tree


SPLIT_INITIAL_REFERENCE = "a6b21479204f13feb41eeb3e668c97b0781ab7e0"
SPLIT_KRR_SOURCE = "805d199265c015b515af11f3e5db640a59203d04"


def _reference_source_anchor(root: Path, revision: str, git_query: gate.GitQuery | None) -> str:
    try:
        gate.git(root, "merge-base", "--is-ancestor", revision, "HEAD", git_query=git_query)
    except subprocess.CalledProcessError as error:
        if error.returncode != 1 or revision != SPLIT_INITIAL_REFERENCE:
            raise
    else:
        return "HEAD"
    manifest = tomllib.loads(gate.git(root, "show", "HEAD:Cargo.toml", git_query=git_query))
    package = manifest.get("package")
    gate.require(isinstance(package, dict) and package.get("name") == "katana-render-html",
                 "initial split reference requires the HTML owner")
    source = gate.git(root, "rev-parse", "--verify", SPLIT_KRR_SOURCE + "^{commit}", git_query=git_query).strip()
    gate.require(source == SPLIT_KRR_SOURCE, "fixed KRR split source differs")
    gate.git(root, "merge-base", "--is-ancestor", revision, source, git_query=git_query)
    return source


def _verify_harness(root: Path, old_head: str, old: gate.SourceRecords,
                    current: gate.SourceRecords, git_query: gate.GitQuery | None, *,
                    anchor: str = "HEAD") -> None:
    old_modes = {name: mode for name, _, mode in _tree(root, old_head, git_query)
                 if name.startswith(gate.HARNESS_ROOT)}
    reference_modes = {name: mode for name, _, mode in _tree(root, anchor, git_query)
                       if name.startswith(gate.HARNESS_ROOT)}
    gate.require(bool(old_modes) and all(reference_modes.get(name) == mode
                                        for name, mode in old_modes.items())
                 and all(mode == 0o644 for name, mode in reference_modes.items() if name not in old_modes),
                 "historical harness mode differs")
    def read(revision: str, path: str) -> bytes:
        value = gate._git_output(root, ("show", revision + ":" + path), git_query=git_query)
        if not isinstance(value, bytes):
            raise ValueError("harness Git blob is not binary")
        return value
    if anchor == "HEAD":
        verify_harness_sources(old, current, old_head, read)
    else:
        current_modes = {name: mode for name, _, mode in _tree(root, "HEAD", git_query)
                         if name.startswith(gate.HARNESS_ROOT)}
        gate.require(all(mode == reference_modes.get(name, 0o644)
                         for name, mode in current_modes.items()), "owner harness mode differs")
        fixed = gate.committed_records(root, anchor, git_query=git_query)
        verify_owner_harness_sources(old, fixed, current, old_head, anchor, read)


def _preflight_harness(root: Path, old_head: str, old_rows: list[tuple[str, str, int]],
                       git_query: gate.GitQuery | None, *, anchor: str = "HEAD") -> None:
    def records(rows: list[tuple[str, str, int]], *, owner: bool = False) -> gate.SourceRecords:
        selected = [(name, oid) for name, oid, _ in rows
                    if name.startswith(gate.HARNESS_ROOT) and name != gate.HARNESS_ROOT + "Cargo.lock"]
        gate.require(bool(selected), "historical harness source differs")
        if owner:
            selected.extend((name, oid) for name, oid, _ in rows if name == "Cargo.lock")
        oids = tuple(oid for _, oid in selected)
        payload = gate._git_output(root, ("cat-file", "--batch"), git_query=git_query,
                                   input_bytes="".join(oid + "\n" for oid in oids).encode())
        if not isinstance(payload, bytes):
            raise ValueError("harness Git batch is not binary")
        values = gate._committed_blob_records(payload, oids)
        return {name: value for (name, _), value in zip(selected, values, strict=True)}
    _verify_harness(root, old_head, records(old_rows), records(_tree(root, "HEAD", git_query), owner=anchor != "HEAD"),
                    git_query, anchor=anchor)


def verify_historical_harness(root: Path, selected: reference.ActiveReference, historical: gate.SourceRecords,
                              old_lock: bytes, *, git_query: gate.GitQuery | None = None) -> None:
    """Apply the same historical source and closure checks at every evidence entry point."""
    anchor = _reference_source_anchor(root, selected.source_head, git_query)
    controller = gate.committed_records(root, git_query=git_query)
    _verify_harness(root, selected.source_head, historical, controller, git_query, anchor=anchor)
    current_lock = (root / gate.HARNESS_ROOT / "Cargo.lock").read_bytes()
    digest = selected.build_pins["lockSha256"]
    if anchor == "HEAD":
        verify_harness_closure(old_lock, current_lock, digest)
    else:
        verify_split_harness_closure(old_lock, current_lock, digest, product_lock=committed_product_lock(root))
