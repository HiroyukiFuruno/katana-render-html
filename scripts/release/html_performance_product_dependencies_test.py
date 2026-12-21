"""Regressions for current-toolchain measurements and historical evidence."""
from __future__ import annotations

import hashlib
import json
import unittest

from html_performance_harness_dependency_closure import verify_split_harness_closure

HTML = "katana-render-html"
KRR = "katana-render-runtime"
SUPPORT = "katana-render-support"
DRIVER = "krr-html-performance-harness"


def package(name: str, version: str, *edges: str, local: bool = False, digit: str = "a") -> bytes:
    registry = "" if local else (
        'source = "registry+https://github.com/rust-lang/crates.io-index"\n'
        f'checksum = "{digit * 64}"\n'
    )
    return (
        f'[[package]]\nname = "{name}"\nversion = "{version}"\n'
        f'{registry}dependencies = {json.dumps(edges)}\n'
    ).encode()


_HEADER = b"version = 3\n"
_SDK = package(KRR, "0.4.23", digit="c")
_OLD = (_HEADER + _SDK + package(KRR, "0.4.24", local=True)
        + package(DRIVER, "0.1.0", KRR + " 0.4.23", KRR + " 0.4.24", "serde", "nix", "tempfile", local=True)
        + package("serde", "1.0.0") + package("nix", "0.31.0") + package("tempfile", "3.0.0"))
_PIN = hashlib.sha256(_OLD).hexdigest()
_PACKAGES = (package("serde", "1.1.0", "child") + package("child", "2.0.0", digit="b")
             + package("nix", "0.32.0") + package("tempfile", "3.1.0"))
_PRODUCT = (_HEADER + package(HTML, "0.4.27", SUPPORT, "serde", "nix", "tempfile", local=True)
            + package(SUPPORT, "0.1.0", "serde", "nix", "tempfile", digit="e") + _PACKAGES)
_CURRENT = (_HEADER + _SDK + package(HTML, "0.4.27", SUPPORT, "serde", "nix", local=True)
            + package(SUPPORT, "0.1.0", "serde", digit="e") + _PACKAGES
            + package(DRIVER, "0.1.0", KRR, HTML, SUPPORT, "serde", "nix", "tempfile", local=True))


class ProductDependenciesTest(unittest.TestCase):
    def test_latest_graph_tracks_the_product(self) -> None:
        verify_split_harness_closure(_OLD, _CURRENT, _PIN, product_lock=_PRODUCT)
        with self.assertRaises(ValueError):
            verify_split_harness_closure(_OLD, _CURRENT, _PIN)

    def test_product_drift_rejected_even_with_a_valid_registry_checksum(self) -> None:
        for altered in (
            _PRODUCT.replace(b"b" * 64, b"a" * 64),
            _PRODUCT.replace(b'"2.0.0"', b'"2.0.1"'),
            _PRODUCT.replace(b'["child"]', b'[]'),
            _PRODUCT.replace(b'"0.4.27"', b'"0.4.28"'),
            _PRODUCT.replace(b'"serde", "nix"', b'"nix"', 1),
            _PRODUCT.replace(b'e' * 64, b'f' * 64),
        ):
            with self.subTest(digest=hashlib.sha256(altered).hexdigest()):
                with self.assertRaises(ValueError):
                    verify_split_harness_closure(_OLD, _CURRENT, _PIN, product_lock=altered)

    def test_new_dependency_cannot_change_measurement_roots_or_rewrite_history(self) -> None:
        for altered in (
            _CURRENT.replace(b', "tempfile"]', b', "child"]'),
            _CURRENT.replace(b'["serde"]', b'["serde", "nix"]'),
            _CURRENT.replace(b'c' * 64, b'f' * 64),
        ):
            with self.assertRaises(ValueError):
                verify_split_harness_closure(_OLD, altered, _PIN, product_lock=_PRODUCT)
        with self.assertRaisesRegex(ValueError, "immutable pin"):
            verify_split_harness_closure(_OLD + b"\n", _CURRENT, _PIN, product_lock=_PRODUCT)

    def test_untrusted_source_cannot_be_admitted_by_editing_both_locks(self) -> None:
        for old, new in ((b"github.com", b"example.invalid"), (b"b" * 64, b"0" * 64)):
            with self.assertRaises(ValueError):
                verify_split_harness_closure(
                    _OLD, _CURRENT.replace(old, new), _PIN, product_lock=_PRODUCT.replace(old, new)
                )
