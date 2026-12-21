from __future__ import annotations

from html_verification_context import JsonObject, gate
from html_verification_objects import json_array, json_object
from html_verification_pointer_fixture import PointerFixture


class NavigationTest(PointerFixture):
    @classmethod
    def toc_evidence(cls) -> JsonObject:
        source_sha = "a" * 64
        links: list[JsonObject] = []
        steps: list[JsonObject] = []
        previous_hash = ""
        for index, destination in enumerate(("#a", "#b", "#c")):
            pointer_trace: list[JsonObject] = [
                {"kind": kind, "targetNodeId": 20 + index, "x": 12.0 + index,
                 "y": 20.0, "preFrame": {"generation": index + 1, "scrollY": float(index)},
                 "postFrame": {"generation": index + 1, "scrollY": float(index)}}
                for kind in ("move", "down", "up")
            ]
            steps.extend(pointer_trace)
            links.append({
                "destination": destination,
                "hash": destination,
                "hashBefore": previous_hash,
                "hashAfter": destination,
                "scrollY": float(index),
                "frame": {"generation": index + 1, "contentHeight": 1500.0,
                          "scrollY": float(index)},
                "targetVisible": True,
                "sourceSha256": source_sha,
                "capturePath": f"/captures/toc-{index}.png",
                "captureSha256": str(index + 1) * 64,
                "svgPath": f"/captures/toc-{index}.svg",
                "svgSha256": str(index + 4) * 64,
                "pointerTrace": pointer_trace,
            })
            previous_hash = destination
        return {
            "schema": "krr-html84-operation-evidence-v1",
            "kind": "navigation-all-pointer-clicks",
            "status": "observed",
            "sourceSha256Before": source_sha,
            "sourceSha256After": source_sha,
            "preFrame": {"generation": 1, "scrollY": 0},
            "postFrame": {"generation": 4, "scrollY": 2.0},
            "target": {"visible": True, "nodeId": 20, "selector": "#a"},
            "state": {"before": {}, "after": {}},
            "steps": steps,
            "delivery": "session-load",
            "links": links,
        }

    def test_all_toc_replays_actual_anchor_pointer_trace_without_invented_scroll(self) -> None:
        stream = gate.catalog_operation_stream("navigation-all-pointer-clicks", self.toc_evidence())
        self.assertEqual(len(stream), 9)
        self.assertEqual([item["kind"] for item in stream], [
            "pointer_move", "pointer_down", "pointer_up",
            "pointer_move", "pointer_down", "pointer_up",
            "pointer_move", "pointer_down", "pointer_up",
        ])

    def test_all_toc_rejects_hash_frame_source_capture_and_pointer_mismatch(self) -> None:
        evidence = self.toc_evidence()
        json_object(json_array(evidence["links"])[1])["hashBefore"] = "#c"
        with self.assertRaisesRegex(ValueError, "hash transition"):
            gate.catalog_operation_stream("navigation-all-pointer-clicks", evidence)

        evidence = self.toc_evidence()
        link = json_object(json_array(evidence["links"])[0])
        json_object(link["frame"])["scrollY"] = 10.0
        with self.assertRaisesRegex(ValueError, "frame/scroll"):
            gate.catalog_operation_stream("navigation-all-pointer-clicks", evidence)

        evidence = self.toc_evidence()
        json_object(json_array(evidence["links"])[0])["sourceSha256"] = "b" * 64
        with self.assertRaisesRegex(ValueError, "source differs"):
            gate.catalog_operation_stream("navigation-all-pointer-clicks", evidence)

        evidence = self.toc_evidence()
        json_object(json_array(evidence["links"])[2])["capturePath"] = "/captures/toc-1.png"
        with self.assertRaisesRegex(ValueError, "separate capture"):
            gate.catalog_operation_stream("navigation-all-pointer-clicks", evidence)

        evidence = self.toc_evidence()
        json_array(evidence["steps"])[1] = dict(json_object(json_array(evidence["steps"])[1]), x=-1.0)
        with self.assertRaisesRegex(ValueError, "top-level steps"):
            gate.catalog_operation_stream("navigation-all-pointer-clicks", evidence)

    def test_pointer_trace_cannot_be_replaced_by_generic_steps(self) -> None:
        malformed = self.pointer_steps()
        malformed[1]["targetNodeId"] = 8
        with self.assertRaisesRegex(ValueError, "target or coordinates differ"):
            gate.catalog_operation_stream("navigation-pointer-click", {"steps": malformed})
