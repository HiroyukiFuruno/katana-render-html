from __future__ import annotations

from pathlib import Path
from typing import NamedTuple, cast

import verify_html_performance_evidence as gate
from html_production_pins import FilePin
from html_production_receipts import _receipt_file_pin
from html_production_worker_files import write_exclusive
from html_production_worker_types import IncompleteWorkerPair


class WorkerPrefix(NamedTuple):
    output: Path
    samples: list[gate.JsonObject]
    loads: list[dict[str, float]]
    attempts: list[gate.JsonObject]

    def attempt_pins(self) -> list[FilePin]:
        return [
            _receipt_file_pin(attempt["attemptRecord"], "incomplete worker attempt")
            for attempt in self.attempts
        ]

    def save(
        self, folder: Path, arm: str, pair: int, binary: Path, binary_sha: str,
        report: gate.JsonObject,
    ) -> gate.JsonObject:
        pin = write_exclusive(folder / "reports" / f"{arm}-{pair}.prefix.json", report)
        return {
            "report": pin,
            "order": {
                "arm": arm, "pair_index": pair, "executable": str(binary),
                "executable_sha256": binary_sha, "output": str(self.output),
                "workerLoads": self.loads, "workerAttempts": self.attempts,
            },
        }


def restore_worker_prefix(
    resumed: IncompleteWorkerPair, arm: str, binary: Path, binary_sha: str,
) -> WorkerPrefix:
    saved = resumed.order
    gate.require(saved["arm"] == arm and saved["executable"] == str(binary)
                 and saved["executable_sha256"] == binary_sha,
                 "incomplete worker identity differs")
    output = Path(gate._text(saved["output"], "incomplete worker output"))
    loads = cast(list[dict[str, float]], saved["workerLoads"])
    attempts = gate._objects(saved["workerAttempts"], "incomplete worker attempts")
    return WorkerPrefix(output, list(resumed.samples), list(loads), list(attempts))
