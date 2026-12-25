from __future__ import annotations

import json
from pathlib import Path

import html_performance_inventory as inventory_ops
import verify_html_performance_evidence as gate
from html_production_process import _measurement_command


def inventory(path: Path, *, digest_cache: inventory_ops.DigestCache | None = None) -> gate.JsonObject:
    return inventory_ops.inventory(path, digest_cache=digest_cache)


def file_state(path: Path) -> gate.JsonObject:
    return {"path": str(path), "exists": path.is_file(), "sha256": gate.sha256(path) if path.is_file() else None}


def _live_checkout(root: Path, log_directory: Path) -> gate.JsonObject:
    gate.require_no_git_replacements(root)
    result = _measurement_command(
        ["bun", "run", "scripts/html/native-live-source-observation.ts", "--root", str(root)],
        cwd=root, role="preflight", log_directory=log_directory,
    )
    observed = gate._object(json.loads(result.stdout, object_pairs_hook=gate.unique_object),
                            "live checkout observation")
    gate.require(observed.get("schema") == "krr-html-performance-live-source-observation-v1"
                 and observed.get("root") == str(root), "live checkout observation identity differs")
    gate.require_no_git_replacements(root)
    return observed
