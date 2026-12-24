"""Verify migration of the reviewed harness into its owning HTML checkout."""
from __future__ import annotations

import tomllib

from update_html_harness import align_manifest, product_versions

from html_performance_harness_equivalence import (
    MAIN,
    MANIFEST,
    NATIVE_FRAME_CAPTURE,
    LOCK,
    PROBE,
    PROBE_FRAME,
    PROBE_HTML_FIDELITY_TESTS,
    PROBE_NAMES,
    PROBE_TEST,
    ROOT,
    ReadBlob,
    Records,
    _checked_blob,
    _replace_once,
    verify_harness_sources,
)

_KRR_EXAMPLES = "crates/katana-render-runtime/examples/"
_OWNER_MOVED_FILES = {
    NATIVE_FRAME_CAPTURE: _KRR_EXAMPLES + "html_fidelity_probe.rs",
    PROBE_FRAME: _KRR_EXAMPLES + "probe/frame.rs",
    PROBE_HTML_FIDELITY_TESTS: _KRR_EXAMPLES + "probe/html_fidelity_probe_tests.rs",
    PROBE_NAMES: _KRR_EXAMPLES + "probe/names.rs",
}


def _owner_manifest_equivalent(old: bytes, current: bytes, product_lock: bytes) -> None:
    """Bind the candidate to this checkout and shared support to its registry version."""
    versions = product_versions(product_lock)
    support = versions["katana-render-support"]
    original = tomllib.loads(align_manifest(old.decode("utf8"), versions))
    revised = tomllib.loads(current.decode("utf8"))
    if revised.pop("bin", None) is not None:
        raise ValueError("owner harness diagnostic target was not removed")
    if original.pop("bin", None) != [{"name": "diagram_resource_probe", "path": "src/bin/diagram_resource_probe.rs"}]:
        raise ValueError("historical harness diagnostic target differs")
    old_dependencies = original.pop("dependencies")
    new_dependencies = revised.pop("dependencies")
    old_candidate = old_dependencies.pop("candidate", None)
    new_candidate = new_dependencies.pop("candidate", None)
    if old_candidate != {"package": "katana-render-runtime", "path": "../../../crates/katana-render-runtime", "optional": True}:
        raise ValueError("historical candidate dependency differs")
    if new_candidate != {"package": "katana-render-html", "path": "../../../", "optional": True}:
        raise ValueError("owner candidate dependency is not bound to the measured source")
    if new_dependencies.pop("katana-render-support", None) != {"version": support, "registry": "crates-io"}:
        raise ValueError("owner support dependency is not registry-bound")
    if old_dependencies != new_dependencies or original != revised:
        raise ValueError("owner harness package settings differ")


def _owner_main_equivalent(old: bytes, current: bytes) -> None:
    source = old.decode("utf8")
    updated = _replace_once(
        source,
        '#[path = "../../../../crates/katana-render-runtime/examples/html_fidelity_probe.rs"]',
        '#[path = "native_frame_capture.rs"]',
    )
    updated = _replace_once(
        updated,
        '#[path = "../../../../crates/katana-render-runtime/src/system/process.rs"]\nmod process;',
        "use katana_render_support::process::ProcessService;",
    )
    updated = _replace_once(updated, "use process::ProcessService;\n", "")
    if updated.encode() != current:
        raise ValueError("owner harness main connection differs")


def verify_owner_harness_sources(old: Records, fixed: Records, current: Records,
                                 old_head: str, fixed_head: str, read: ReadBlob) -> None:
    """Verify old KRR -> fixed KRR -> owner without weakening historical checks."""
    def fixed_read(revision: str, path: str) -> bytes:
        return read(fixed_head if revision == "HEAD" else revision, path)

    verify_harness_sources(old, fixed, old_head, fixed_read)
    before = {p: v for p, v in fixed.items() if p.startswith(ROOT) and p != LOCK}
    after = {p: v for p, v in current.items() if p.startswith(ROOT) and p != LOCK}
    removed = set(before) - set(after)
    additions = set(after) - set(before)
    if removed != {PROBE, PROBE_TEST} or additions != set(_OWNER_MOVED_FILES):
        raise ValueError("owner harness inventory differs")
    common = set(before) & set(after)
    allowed = {MANIFEST, MAIN}
    if any(before[path] != after[path] for path in common if path not in allowed):
        raise ValueError("owner harness source differs")
    for path, original in _OWNER_MOVED_FILES.items():
        moved = _checked_blob(read, "HEAD", path, current)
        if moved != _checked_blob(read, fixed_head, original, fixed):
            raise ValueError("owner moved harness source differs")
    manifest = _checked_blob(read, "HEAD", MANIFEST, current)
    if "Cargo.lock" not in current:
        raise ValueError("owner product Cargo.lock is absent from the source records")
    product = _checked_blob(read, "HEAD", "Cargo.lock", current)
    _owner_manifest_equivalent(_checked_blob(read, fixed_head, MANIFEST, fixed), manifest, product)
    _owner_main_equivalent(_checked_blob(read, fixed_head, MAIN, fixed),
                           _checked_blob(read, "HEAD", MAIN, current))
