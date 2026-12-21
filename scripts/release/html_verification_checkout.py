from __future__ import annotations

import subprocess
from pathlib import Path

import html_verify_capacity
from html_verification_context import JsonObject, gate
from html_verification_measurements import MeasurementFixture


class CheckoutFixture(MeasurementFixture):
    def _program_checkout(self, root: Path, commit_label: str | None = None, *,
                          mode_path: Path | None = None, executable: bool = False) -> JsonObject:
        html_verify_capacity._cargo_capacity_guard()
        from shared_capacity import load_shared_capacity_module

        source_digest = load_shared_capacity_module("cargo_capacity_guard_records").source_digest

        if commit_label is not None:
            subprocess.run(["git", "-C", str(root), "add", "-A"], check=True)
            if mode_path is not None:
                subprocess.run(["git", "-C", str(root), "update-index",
                                "--chmod=+x" if executable else "--chmod=-x", str(mode_path)], check=True)
            subprocess.run(["git", "-C", str(root), "-c", "user.name=Unit", "-c",
                            "user.email=unit@example.invalid", "commit", "-qm", commit_label], check=True)
        head = gate.git(root, "rev-parse", "HEAD").strip()
        records = gate.committed_records(root, head)
        rows: list[JsonObject] = [{"path": str(root / path), "sha256": checksum, "size": size}
                                  for path, (checksum, size) in sorted(records.items())]
        return {"schema": "krr-html-performance-live-source-observation-v1", "root": str(root),
                "head": head, "indexSha256": "a" * 64, "statusBase64": "",
                "manifest": {"schema": "krr-native-build-source-manifest-v1", "files": rows,
                             "digest": source_digest(rows)}}

    @staticmethod
    def _historical_lock_verifier(repository: Path) -> bytes:
        return subprocess.run(
            ["git", "-C", str(repository), "show",
             "9e88ede8:scripts/release/verify_html_performance_evidence.py"],
            check=True, capture_output=True,
        ).stdout
