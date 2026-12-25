from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "build"))
from shared_capacity import load_shared_capacity_module, require_capacity_sources

__all__ = (
    "load_shared_capacity_module", "require_capacity_sources",
    "LOCAL_CAPACITY_BASELINE", "REFERENCE_FACTOR", "REFERENCE_STATE_PATH", "LOCAL_CAPACITY_THRESHOLD",
)

_capacity_state = load_shared_capacity_module("cargo_capacity_guard_state")
_capacity_records = load_shared_capacity_module("cargo_capacity_guard_records")
LOCAL_CAPACITY_BASELINE = _capacity_state.REFERENCE_BASELINE_BYTES
REFERENCE_FACTOR = _capacity_state.REFERENCE_FACTOR
REFERENCE_STATE_PATH = _capacity_state.REFERENCE_STATE_PATH
LOCAL_CAPACITY_THRESHOLD = _capacity_state.REFERENCE_THRESHOLD_BYTES
