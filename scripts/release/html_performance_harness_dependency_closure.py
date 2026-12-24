"""Strict comparison of the HTML harness's non-SDK Cargo.lock closure."""
from __future__ import annotations

import hashlib
import re
import subprocess
import sys
from collections.abc import Callable, Mapping
from pathlib import Path

from html_performance_product_dependencies import ProductDependencies
from html_performance_cargo_graph import (
    PackageId,
    PackageRecord,
    raw_packages,
    harness_graph,
)

_SHA256 = re.compile(r"[0-9a-f]{64}\Z")
_SDK_PACKAGE = "katana-render-runtime"
_REGISTRY_INDEX = "registry+https://github.com/rust-lang/crates.io-index"
_SPLIT_HTML_PACKAGE = "katana-render-html"
_SPLIT_SUPPORT_PACKAGE = "katana-render-support"
_SPLIT_RUNTIME_VERSION = "0.4.23"
_PRE_SPLIT_CANDIDATE_VERSION = "0.4.24"
_SPLIT_HTML_VERSION = "0.4.26"
_SPLIT_SUPPORT_VERSION = "0.1.0"
RETAINED_UTF8_ITER_VERSION = "1.0.4"
_RETAINED_PACKAGE = "utf8_iter"
_CARGO_LOCK_PATH = "scripts/html/performance-harness/Cargo.lock"
CommandRunner = Callable[..., subprocess.CompletedProcess[bytes]]


def _harness_closure(
    lock_bytes: bytes,
) -> tuple[PackageId, tuple[PackageId, ...], dict[PackageId, PackageRecord]]:
    graph, harness = harness_graph(lock_bytes)
    sdk = {identity for identity in graph if identity[0] == _SDK_PACKAGE}
    roots, closure = _harness_closure_for_sdk_set(graph, harness, sdk, label="SDK package")
    return harness, roots, closure


def verify_harness_closure(parent_lock: bytes, current_lock: bytes, expected_parent_sha256: str) -> None:
    """Require the pinned parent lock and candidate to have identical non-SDK closure."""
    if not isinstance(expected_parent_sha256, str) or not _SHA256.fullmatch(expected_parent_sha256):
        raise ValueError("parent Cargo.lock pin is invalid")
    if hashlib.sha256(parent_lock).hexdigest() != expected_parent_sha256:
        raise ValueError("parent Cargo.lock bytes differ from immutable pin")
    if _harness_closure(parent_lock) != _harness_closure(current_lock):
        raise ValueError("HTML harness non-SDK Cargo dependency closure differs")


def _split_sdk_identities(
    graph: Mapping[PackageId, PackageRecord], product: ProductDependencies | None,
) -> tuple[set[PackageId], PackageId]:
    """Validate the three identities owned by the split HTML SDK boundary."""
    runtime = (_SDK_PACKAGE, _SPLIT_RUNTIME_VERSION, _REGISTRY_INDEX)
    html = product.html if product else (_SPLIT_HTML_PACKAGE, _SPLIT_HTML_VERSION, None)
    support = product.support if product else (_SPLIT_SUPPORT_PACKAGE, _SPLIT_SUPPORT_VERSION, _REGISTRY_INDEX)
    expected = {runtime, html, support}
    actual = {identity for identity in graph if identity[0] in {
        _SDK_PACKAGE, _SPLIT_HTML_PACKAGE, _SPLIT_SUPPORT_PACKAGE,
    }}
    if actual != expected:
        raise ValueError("split HTML SDK identities are missing or foreign")
    runtime_record = graph[runtime]
    if runtime_record[0] is None or not _SHA256.fullmatch(runtime_record[0]):
        raise ValueError("split HTML runtime registry checksum is invalid")
    if graph[html][0] is not None:
        raise ValueError("split HTML owner must be a local package")
    support_checksum = graph[support][0]
    if (support_checksum is None or not _SHA256.fullmatch(support_checksum)
            or support_checksum == "0" * 64):
        raise ValueError("split HTML support must have a non-zero registry checksum")
    return expected, runtime


def _harness_closure_for_sdk_set(
    graph: Mapping[PackageId, PackageRecord],
    harness: PackageId,
    sdk_identities: set[PackageId], *, label: str = "split SDK",
) -> tuple[tuple[PackageId, ...], dict[PackageId, PackageRecord]]:
    sdk_names = {identity[0] for identity in sdk_identities}
    roots = tuple(sorted(edge for edge in graph[harness][1] if edge not in sdk_identities))
    pending = list(roots)
    closure: dict[PackageId, PackageRecord] = {}
    while pending:
        identity = pending.pop()
        if identity in sdk_identities or identity in closure:
            continue
        record = graph.get(identity)
        if record is None:
            raise ValueError("Cargo.lock closure references a missing package")
        if any(edge[0] in sdk_names for edge in record[1]):
            raise ValueError(f"non-SDK harness dependency edge reaches the {label}")
        closure[identity] = record
        pending.extend(record[1])
    if not closure:
        raise ValueError("Cargo.lock harness dependency closure is empty")
    return roots, closure


def verify_split_harness_closure(
    parent_lock: bytes,
    current_lock: bytes,
    expected_parent_sha256: str,
    *, product_lock: bytes | None = None,
) -> None:
    """Require the original split graph for history and the product graph for new builds."""
    if not isinstance(expected_parent_sha256, str) or not _SHA256.fullmatch(expected_parent_sha256):
        raise ValueError("parent Cargo.lock pin is invalid")
    if hashlib.sha256(parent_lock).hexdigest() != expected_parent_sha256:
        raise ValueError("parent Cargo.lock bytes differ from immutable pin")
    parent_graph, parent_harness = harness_graph(parent_lock)
    current_graph, current_harness = harness_graph(current_lock)
    product = ProductDependencies(product_lock) if product_lock is not None else None
    current_sdk, current_runtime = _split_sdk_identities(current_graph, product)
    parent_sdk = {current_runtime, (_SDK_PACKAGE, _PRE_SPLIT_CANDIDATE_VERSION, None)}
    parent_runtime = {identity for identity in parent_graph if identity[0] == _SDK_PACKAGE}
    if parent_runtime != parent_sdk:
        raise ValueError("split HTML runtime does not preserve the crates.io SDK baseline")
    if parent_graph[current_runtime][0] != current_graph[current_runtime][0]:
        raise ValueError("split HTML runtime SDK package differs from parent baseline")
    if (parent_harness != current_harness
            or not parent_sdk.issubset(parent_graph[parent_harness][1])
            or not current_sdk.issubset(current_graph[current_harness][1])):
        raise ValueError("split HTML harness direct SDK dependencies differ")
    parent_roots, parent_closure = _harness_closure_for_sdk_set(
        parent_graph, parent_harness, parent_sdk
    )
    current_roots, current_closure = _harness_closure_for_sdk_set(
        current_graph, current_harness, current_sdk
    )
    if product is not None:
        product.verify(parent_roots, current_roots, current_closure, current_graph[product.support])
    elif (parent_roots, parent_closure) != (current_roots, current_closure):
        raise ValueError("HTML split harness non-SDK Cargo dependency closure differs")


def load_pinned_parent_lock(root: Path, runner: CommandRunner | None = None) -> bytes:
    parent_head, parent_lock_sha256 = _reference_parent_pins()

    command = ["git", "show", f"{parent_head}:{_CARGO_LOCK_PATH}"]
    active_runner = subprocess.run if runner is None else runner
    completed = active_runner(command, cwd=root, check=False, capture_output=True)
    if completed.returncode != 0 or not isinstance(completed.stdout, bytes):
        raise ValueError("immutable HTML performance parent lock is unavailable")
    if hashlib.sha256(completed.stdout).hexdigest() != parent_lock_sha256:
        raise ValueError("immutable HTML performance parent lock differs from its pin")
    return completed.stdout


def verify_utf8_iter_retention(root_lock: bytes, harness_lock: bytes, parent_lock: bytes) -> None:
    _parent_head, parent_lock_sha256 = _reference_parent_pins()

    verify_harness_closure(parent_lock, harness_lock, parent_lock_sha256)
    parent_packages = raw_packages(parent_lock)
    expected_rows = [
        (identity, record)
        for identity, record in parent_packages.items()
        if identity[0] == _RETAINED_PACKAGE
    ]
    if len(expected_rows) != 1:
        raise ValueError("immutable HTML parent does not contain one retained utf8_iter package")
    expected_identity, expected_record = expected_rows[0]
    if (expected_identity[1] != RETAINED_UTF8_ITER_VERSION
            or expected_identity[2] != "registry+https://github.com/rust-lang/crates.io-index"):
        raise ValueError("immutable HTML parent utf8_iter identity differs from retention contract")
    for label, lock_bytes in (("root", root_lock), ("harness", harness_lock)):
        rows = [
            (identity, record)
            for identity, record in raw_packages(lock_bytes).items()
            if identity[0] == _RETAINED_PACKAGE
        ]
        if rows != [(expected_identity, expected_record)]:
            raise ValueError(f"{label} Cargo.lock does not retain the immutable utf8_iter package")


def _reference_parent_pins() -> tuple[str, str]:
    release_dir = str(Path(__file__).resolve().parent)
    sys.path.insert(0, release_dir)
    try:
        from html_performance_reference import PARENT_HEAD, PARENT_LOCK_SHA256
    finally:
        sys.path.remove(release_dir)
    return PARENT_HEAD, PARENT_LOCK_SHA256
