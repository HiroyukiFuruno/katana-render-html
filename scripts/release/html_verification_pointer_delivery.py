from __future__ import annotations

from html_verification_context import gate
from html_verification_pointer_fixture import PointerFixture


class PointerDeliveryTest(PointerFixture):
    def test_pointer_stream_uses_only_observed_target_coordinates(self) -> None:
        stream = gate.catalog_operation_stream("input-state-selected", {
            "steps": self.pointer_steps(),
        })
        self.assertEqual([item["kind"] for item in stream],
                         ["pointer_move", "pointer_down", "pointer_up"])
        self.assertEqual(stream[0]["x"], 12.5)
        self.assertEqual(stream[1]["button"], 0)

    def test_pointer_stream_accepts_only_physically_present_optional_frame_trace(self) -> None:
        steps = self.pointer_steps()
        frame = {"generation": 2, "contentHeight": 100.0, "scrollY": 0}
        for step in steps:
            step["preFrame"] = frame
            step["postFrame"] = frame
        stream = gate.catalog_operation_stream("input-state-selected", {"steps": steps})
        self.assertEqual(len(stream), 3)

    def test_pointer_frame_accepts_both_observed_producer_shapes(self) -> None:
        for frame in (
            {"generation": 2, "contentHeight": 100.0, "scrollY": 0.0},
            {"generation": 2, "scrollY": 0.0},
        ):
            steps = self.pointer_steps()
            for step in steps:
                step["preFrame"] = frame
                step["postFrame"] = frame
            with self.subTest(frame=frame):
                self.assertEqual(len(gate.catalog_operation_stream(
                    "input-state-selected", {"steps": steps})), 3)

    def test_pointer_frame_rejects_negative_nonfinite_and_unknown_fields(self) -> None:
        invalid_frames = (
            {"generation": 2, "contentHeight": -1.0, "scrollY": 0.0},
            {"generation": 2, "contentHeight": float("nan"), "scrollY": 0.0},
            {"generation": 2, "contentHeight": 100.0, "scrollY": -1.0},
            {"generation": 2, "contentHeight": 100.0, "scrollY": 0.0, "extra": True},
        )
        for frame in invalid_frames:
            steps = self.pointer_steps()
            for step in steps:
                step["preFrame"] = frame
                step["postFrame"] = frame
            with self.subTest(frame=frame), self.assertRaisesRegex(ValueError, "frame identity"):
                gate.catalog_operation_stream("input-state-selected", {"steps": steps})

    def test_static_load_does_not_create_an_input_stream(self) -> None:
        self.assertEqual(gate.catalog_operation_stream(
            "load-and-observe-target", {"delivery": "session-load"}), [])
