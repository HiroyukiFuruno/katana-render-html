from __future__ import annotations

from pathlib import Path

import html_performance_owner_lock
import verify_html_performance_evidence as gate


def _fresh_owner_harness_lock(root: Path) -> tuple[bytes, str] | None:
    """Authenticate the live split harness for new and resumed measurement batches."""
    harness_lock = root / gate.HARNESS_ROOT / "Cargo.lock"
    current_lock_sha = gate.sha256(harness_lock)
    if current_lock_sha == gate.LOCK_SHA:
        return None
    owner_lock = html_performance_owner_lock.admit_owner_harness_lock(root)
    gate.require(owner_lock[1] == current_lock_sha, "owner harness lock differs")
    return owner_lock
