from __future__ import annotations

from pathlib import Path
from typing import TYPE_CHECKING

from html_verification_context import JsonObject, gate
from html_verification_objects import json_array_at, json_object_at

if TYPE_CHECKING:
    from html_verification_measurements import MeasurementFixture


def create_reports(
    self: MeasurementFixture, attempt: str, index: int, width: int, height: int,
    snapshot_pin: JsonObject, expected: JsonObject, manifest: JsonObject,
) -> list[Path]:
    binary_refs = self.binary_refs
    reports: list[Path] = []
    for pair in range(5):
        for arm in (("baseline", "candidate") if pair % 2 == 0 else ("candidate", "baseline")):
            raw_arm = "baseline-0.4.23" if arm == "baseline" else arm
            provenance = {
                **json_object_at(expected, "provenance"),
                "binary_sha256": binary_refs[arm]["sha256"],
                "source_snapshot_sha256": snapshot_pin["sha256"],
                "deps_lock_sha256": gate.LOCK_SHA,
            }
            samples = []
            for sample in range(5):
                phases: dict[str, object] = {
                    p: {
                        "elapsed_ms": 10,
                        "peak_rss_bytes": 100,
                        "frame": {
                            "viewport": expected["viewport"],
                            "pixel_bytes": width * height * 4,
                        },
                    }
                    for p in gate.PHASES
                }
                json_object_at(phases, "full_y").update(
                    actual_bottom=True,
                    scroll_steps=3,
                    max_scroll=1000,
                    final_scroll_y=1000,
                    max_frame_elapsed_ms=10,
                )
                json_object_at(phases, "full_y", "frame")["scroll_y"] = 1000
                phases["post_operation"] = {
                    "operation": expected["operation"],
                    "expected_dom_state_sha256": expected["expected_dom_state_sha256"],
                    "measurement": phases["post_operation"],
                    "generation_before": 1,
                    "generation_after": 2,
                    "pixel_sha_before": "2" * 64,
                    "pixel_sha_after": "3" * 64,
                    "visual_change_observed": True,
                }
                resized_viewport = {"width": width - max(width // 4, 1), "height": height, "scale": 1}
                phases["same_session_resize"] = {
                    "measurement": {
                        "elapsed_ms": 10,
                        "peak_rss_bytes": 100,
                        "frame": {"viewport": resized_viewport,
                                  "pixel_bytes": resized_viewport["width"] * height * 4},
                    },
                    "resize_evidence": {
                        "from_viewport": expected["viewport"],
                        "to_viewport": resized_viewport,
                        "generation_before": 2,
                        "generation_after": 3,
                        "real_raster_frame": True,
                    },
                }
                samples.append(
                    {"sample": sample, "viewport": expected["viewport"], "phases": phases}
                )
            report: JsonObject = {
                "arm": raw_arm,
                "measurement_executed": True,
                "pair_index": pair,
                "source_sha256": expected["fixture_sha256"],
                "viewport": expected["viewport"],
                "operation_plan_sha256": expected["operation_plan_sha256"],
                "operation": expected["operation"],
                "expected_dom_state_sha256": expected["expected_dom_state_sha256"],
                "provenance": provenance,
                "sample_count": 5,
                "samples": samples,
            }
            pin = self.add_file(attempt + f"/reports/{arm}-{pair}.json", f"{index}/reports/{arm}-{pair}.json", report)
            json_array_at(expected, "reportPins").append(pin)
            json_array_at(manifest, "order").append(
                {
                    "arm": arm,
                    "pair_index": pair,
                    "executable": binary_refs[arm]["path"],
                    "executable_sha256": binary_refs[arm]["sha256"],
                    "output": pin["path"],
                    "load_ratio_before": 0.2,
                    "load_ratio_after": 0.2,
                    "workerLoads": [{"before": 0.2, "after": 0.2} for _ in range(5)],
                }
            )
            reports.append(self.bundle / f"{index}/reports/{arm}-{pair}.json")
    return reports
