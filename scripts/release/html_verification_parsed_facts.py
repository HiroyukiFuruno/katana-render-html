from __future__ import annotations

import hashlib
import tempfile
import unittest
from collections.abc import Sequence
from pathlib import Path

from html_verification_context import gate


class ParsedFactsTest(unittest.TestCase):
    def test_blob_fact_cache_reuses_measured_working_set(self) -> None:
        oids = tuple(f"{index:040x}" for index in range(1, 8635))
        batches: list[tuple[str, ...]] = []

        def query(root: Path, args: Sequence[str], input_bytes: bytes | None, text: bool) -> bytes:
            if args[0] == "ls-tree":
                selected = oids[:8419] if args[-1] == "first" else oids[215:]
                return b"".join(f"100644 blob {oid}\tfile-{index}\0".encode()
                                for index, oid in enumerate(selected))
            if input_bytes is None:
                raise AssertionError("missing Git batch input")
            requested = tuple(input_bytes.decode("ascii").splitlines())
            batches.append(requested)
            return b"".join(f"{oid} blob 1\nx\n".encode() for oid in requested)

        root = Path("/working-set-fixture")
        for ref in ("first", "second", "first", "second"):
            gate.committed_records(root, ref, git_query=query)
        self.assertEqual([len(batch) for batch in batches], [8419, 215])

    def test_blob_fact_cache_evicts_least_recently_used_at_capacity(self) -> None:
        capacity = 32768
        oids = tuple(f"{index:040x}" for index in range(1, capacity + 2))
        batches: list[tuple[str, ...]] = []
        def query(root: Path, args: Sequence[str], input_bytes: bytes | None, text: bool) -> bytes:
            if args[0] == "ls-tree":
                if args[-1] == "full":
                    selected = oids[:capacity]
                elif args[-1] == "over":
                    selected = oids
                elif args[-1] == "new":
                    selected = (oids[-1],)
                elif args[-1] == "second":
                    selected = (oids[1],)
                else:
                    selected = (oids[0],)
                return b"".join(f"100644 blob {oid}\tfile-{index}\0".encode()
                                for index, oid in enumerate(selected))
            if input_bytes is None:
                raise AssertionError("missing Git batch input")
            requested = tuple(input_bytes.decode("ascii").splitlines())
            batches.append(requested)
            return b"".join(f"{oid} blob 1\nx\n".encode() for oid in requested)
        root = Path("/bounded-facts-fixture")
        gate.committed_records(root, "full", git_query=query)
        gate.committed_records(root, "old", git_query=query)
        gate.committed_records(root, "new", git_query=query)
        gate.committed_records(root, "old", git_query=query)
        gate.committed_records(root, "second", git_query=query)
        self.assertEqual([len(batch) for batch in batches], [capacity, 1, 1])
        self.assertEqual(batches[-1], (oids[1],))

        def fresh_query(root: Path, args: Sequence[str], input_bytes: bytes | None, text: bool) -> bytes:
            return query(root, args, input_bytes, text)

        oversized = gate.committed_records(root, "over", git_query=fresh_query)
        self.assertEqual(len(oversized), capacity + 1)
        self.assertEqual(list(oversized), [f"file-{index}" for index in range(capacity + 1)])
        self.assertTrue(all(value == (hashlib.sha256(b"x").hexdigest(), 1)
                            for value in oversized.values()))
        self.assertEqual(len(batches[-1]), capacity + 1)

    def test_file_sha256_matches_empty_and_multiple_chunks(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            path = Path(temporary) / "payload"
            for content in (b"", b"content" * 200000):
                path.write_bytes(content)
                self.assertEqual(gate.sha256(path), hashlib.sha256(content).hexdigest())
            path.unlink()
            with self.assertRaises(FileNotFoundError):
                gate.sha256(path)
