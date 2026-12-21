from __future__ import annotations

import re
from collections.abc import Mapping, Sequence
from pathlib import Path

from html_verify_committed import committed_records
from html_verify_contracts import SharedCurrentSource
from html_verify_fields import GitQuery, JsonObject, SourceRecords
from html_verify_git import _git_output, git, records_map
from html_verify_guard import require, sha256
from html_verify_json_fields import _array, _text


def current_source(root: Path, before: JsonObject, *, git_query: GitQuery | None = None) -> SourceRecords:
    require(before["schema"] == "krr-native-build-source-inventory-v1", "unsupported source schema")
    require(before["sourceManifestSchema"] == "krr-native-build-source-manifest-v1", "unsupported source manifest")
    require(before["head"] == git(root, "rev-parse", "HEAD", git_query=git_query).strip(), "stale source HEAD")
    require(not git(root, "status", "--porcelain=v1", "--untracked-files=all", git_query=git_query), "release source is dirty or untracked")
    origin = Path(_text(before["root"], "source root"))
    require(origin.is_absolute(), "absolute source root required")
    def relative(name: str) -> str:
        return str(Path(name).relative_to(origin))
    committed = committed_records(root, git_query=git_query)
    saved_tracked = [relative(_text(p, "tracked path")) for p in _array(before["trackedPaths"], "tracked paths")]
    require(len(set(saved_tracked)) == len(saved_tracked) and set(saved_tracked) == set(committed), "committed source membership differs")
    require(before["untrackedPaths"] == [] and before["missingTrackedPaths"] == [], "measured source is untracked or missing")
    saved = {relative(p): value for p, value in records_map(before["files"]).items()}
    require(saved == committed, "measured source differs from complete committed HEAD blobs")
    for name, (checksum, size) in committed.items():
        path = root / name
        require(path.is_file() and not path.is_symlink() and path.stat().st_size == size and sha256(path) == checksum, "working source differs from committed HEAD: " + name)
    return saved


def _shared_current_source(root: Path, before: JsonObject, shared: SharedCurrentSource) -> SourceRecords:
    require(root == shared.root, "shared source root differs")
    require(before.get("schema") == "krr-native-build-source-inventory-v1"
            and before.get("sourceManifestSchema") == "krr-native-build-source-manifest-v1"
            and before.get("head") == shared.head, "shared source identity differs")
    origin = Path(_text(before.get("root"), "source root"))
    require(origin.is_absolute() and origin == shared.origin, "shared source origin differs")
    tracked = [str(Path(_text(path, "tracked path")).relative_to(origin))
               for path in _array(before.get("trackedPaths"), "tracked paths")]
    saved = {str(Path(path).relative_to(origin)): value
             for path, value in records_map(before.get("files")).items()}
    require(len(tracked) == len(set(tracked)) and set(tracked) == set(shared.records)
            and before.get("untrackedPaths") == [] and before.get("missingTrackedPaths") == []
            and saved == shared.records, "shared source inventory differs")
    return saved


def _source_for_validation(root: Path, before: JsonObject, *, git_query: GitQuery | None,
                           reuse_context: object,
                           shared_source: SharedCurrentSource | None = None) -> SourceRecords:
    if reuse_context is None:
        return (_shared_current_source(root, before, shared_source) if shared_source is not None
                else current_source(root, before, git_query=git_query))
    require(shared_source is None, "source reuse cannot share a current source")
    from html_performance_source_reuse import SourceReuseContext
    if not isinstance(reuse_context, SourceReuseContext):
        raise ValueError("invalid source reuse context")
    require(before.get("schema") == "krr-native-build-source-inventory-v1"
            and before.get("sourceManifestSchema") == "krr-native-build-source-manifest-v1"
            and before.get("head") == reuse_context.measured_head, "measured source identity differs")
    origin = Path(_text(before["root"], "source root"))
    require(origin.is_absolute(), "absolute source root required")
    saved_paths = [str(Path(_text(p, "tracked path")).relative_to(origin))
                   for p in _array(before["trackedPaths"], "tracked paths")]
    saved = {str(Path(p).relative_to(origin)): value for p, value in records_map(before["files"]).items()}
    require(len(saved_paths) == len(set(saved_paths)) and set(saved_paths) == set(reuse_context.measured_records)
            and before["untrackedPaths"] == [] and before["missingTrackedPaths"] == []
            and saved == reuse_context.measured_records, "measured committed source differs")
    return saved


def _verified_reuse_context(root: Path, measured_head: str, *, git_query: GitQuery | None,
                            allow_test_changes: bool = False,
                            memory_policy_version: str | None = None,
                            program_records: SourceRecords | None = None,
                            program_modes: Mapping[str, str] | None = None,
                            same_binary_rust: bool = False) -> object:
    from html_performance_source_reuse import validate_reuse_source
    require(re.fullmatch(r"[a-f0-9]{40}", measured_head) is not None, "invalid measured HEAD")
    eligible = git(root, "rev-parse", "HEAD", git_query=git_query).strip()
    def text_query(args: Sequence[str]) -> str:
        return git(root, *args, git_query=git_query)
    def bytes_query(args: Sequence[str]) -> bytes:
        value = _git_output(root, args, git_query=git_query)
        if not isinstance(value, bytes):
            raise ValueError("Git binary query returned text output")
        return value
    current = committed_records(root, eligible, git_query=git_query)
    measured = committed_records(root, measured_head, git_query=git_query)
    if program_records is None and program_modes is None:
        from html_performance_memory_policy import REASSESSMENT_POLICY_VERSIONS

        if memory_policy_version in REASSESSMENT_POLICY_VERSIONS:
            return validate_reuse_source(root, measured_head, current, measured, text_query,
                                         bytes_query, allow_test_changes=allow_test_changes,
                                         allow_zero_scroll_reassessment=True)
        return validate_reuse_source(root, measured_head, current, measured,
                                     text_query, bytes_query, allow_test_changes=allow_test_changes)
    return validate_reuse_source(root, measured_head, current, measured, text_query, bytes_query,
                                 allow_test_changes=allow_test_changes, program_records=program_records,
                                 program_modes=program_modes, same_binary_rust=same_binary_rust)
