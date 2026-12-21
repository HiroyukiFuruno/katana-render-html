from __future__ import annotations

from pathlib import Path
from typing import NamedTuple

import verify_html_performance_evidence as gate
from html_production_pins import FilePin

ExpectedBuild = gate.ExpectedBuild


class ArmBuildResult(NamedTuple):
    configs: list[Path]
    binary: Path
    binary_sha256: str
    proof: gate.JsonObject
    pins: list[FilePin]
