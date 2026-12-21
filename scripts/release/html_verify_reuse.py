from __future__ import annotations

from pathlib import Path

from html_verify_bundle import Bundle
from html_verify_committed import committed_records
from html_verify_current import _verified_reuse_context
from html_verify_fields import GitQuery, JsonObject, SourceRecords
from html_verify_git import _git_output, git
from html_verify_guard import require
from html_verify_json_fields import _object, _text
from html_verify_live import fixed_source_pair
from html_verify_program_auth import _v3_authenticate_programs
from html_verify_program_cache import _v3_program_source


def _host_load_source_records(bundle: Bundle, root: Path, expected: JsonObject,
                              measured_head: str, *, git_query: GitQuery | None,
                              memory_policy_version: str | None = None) -> SourceRecords:
    pair = _object(expected.get("sourcePair"), "host-load source pair")
    if pair.get("schema") != "krr-html-performance-source-epoch-v3":
        return committed_records(root, measured_head, git_query=git_query)
    fixed = bundle.json(pair["epochContextRef"])
    endpoints = [bundle.json(pair[key]) for key in ("beforeContextRef", "endContextRef")]
    return _v3_program_source(root, fixed, endpoints, git_query=git_query,
                              memory_policy_version=memory_policy_version)


def _require_reviewed_same_binary_program(root: Path, live_head: str, *,
                                          git_query: GitQuery | None) -> None:
    from html_performance_source_reuse import (
        SAME_BINARY_REVIEWED_BASE,
        reviewed_same_binary_self,
    )

    require(git(root, "merge-base", SAME_BINARY_REVIEWED_BASE, live_head,
                git_query=git_query).strip() == SAME_BINARY_REVIEWED_BASE,
            "reviewed same-binary base is not an ancestor")
    source = _git_output(root, ("show", live_head + ":scripts/release/html_performance_source_reuse.py"),
                         git_query=git_query)
    require(isinstance(source, bytes) and reviewed_same_binary_self(source),
            "reviewed same-binary source differs")


def _verified_v3_reuse_context(bundle: Bundle, root: Path, measured_head: str,
                               expected: JsonObject, *, git_query: GitQuery | None,
                               memory_policy_version: str | None = None,
                               same_binary_rust: bool = False) -> object:
    from html_performance_source_reuse import _modes

    pair = _object(expected.get("sourcePair"), "v3 source pair")
    require(pair.get("schema") == "krr-html-performance-source-epoch-v3",
            "v3 source reuse requires v3 evidence")
    source = bundle.json(fixed_source_pair(expected)["before"])
    require(source.get("head") == measured_head, "v3 fixed source HEAD differs")
    origin_root = Path(_text(source.get("root"), "v3 source root"))
    require(origin_root == root, "v3 program source root differs")
    fixed = bundle.json(pair["epochContextRef"])
    endpoints = [bundle.json(pair[key]) for key in ("beforeContextRef", "endContextRef")]
    programs = _v3_program_source(root, fixed, endpoints, git_query=git_query,
                                  memory_policy_version=memory_policy_version)
    program_source = _object(fixed.get("programSource"), "v3 program source")
    program_head = _text(program_source.get("head"), "v3 program HEAD")
    raw_tree = _git_output(root, ("ls-tree", "-r", "-z", program_head), git_query=git_query)
    if not isinstance(raw_tree, bytes):
        raise ValueError("v3 program tree differs")
    modes = _modes(raw_tree)
    require(set(programs) <= set(modes), "v3 program modes missing")
    live_head = git(root, "rev-parse", "HEAD", git_query=git_query).strip()
    if same_binary_rust:
        _require_reviewed_same_binary_program(root, live_head, git_query=git_query)
    live_records = committed_records(root, live_head, git_query=git_query)
    live_programs = {path: value for path, value in live_records.items()
                     if path.startswith("scripts/") or path == "Justfile"}
    fixed_items = tuple((name, checksum, size) for name, (checksum, size) in sorted(programs.items()))
    live_items = tuple((name, checksum, size) for name, (checksum, size) in sorted(live_programs.items()))
    _v3_authenticate_programs(root, program_head, fixed_items, ((live_head, live_items),),
                              git_query=git_query, memory_policy_version=memory_policy_version)
    live_tree = _git_output(root, ("ls-tree", "-r", "-z", live_head), git_query=git_query)
    require(isinstance(live_tree, bytes), "current program tree differs")
    if not isinstance(live_tree, bytes):
        raise ValueError("current program tree differs")
    live_modes = _modes(live_tree)
    require(all(modes[path] == live_modes.get(path) for path in programs), "current program mode differs")
    return _verified_reuse_context(
        root, measured_head, git_query=git_query, allow_test_changes=True,
        program_records=live_programs, program_modes={path: live_modes[path] for path in live_programs},
        same_binary_rust=same_binary_rust,
    )
