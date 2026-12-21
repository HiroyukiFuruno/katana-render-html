from __future__ import annotations

from pathlib import Path
from typing import TypedDict


class BatchOptions(TypedDict, total=False):
    fixed_reference: bool
    max_conditions: int
    condition_ids: list[str]
    resume_batch: Path
    reference_parent_wrapper: Path
    reference_parent_wrapper_sha256: str
