from __future__ import annotations

import copy
import json
from unittest.mock import patch

import produce_html_performance_evidence as typed_producer
import verify_html_performance_evidence as gate
from html_measurement_fixture_guard import GuardFixture


class MetadataTest(GuardFixture):
    def test_resolved_metadata_rejects_wrong_arm_origin_version_targets_and_shapes(self) -> None:
        for arm in ("baseline", "candidate"):
            good = self.arm_metadata(arm)
            self.expected(arm)
            cases: list[tuple[tuple[str | int, ...], object]] = [
                (("version",), True), (("version",), "1"), (("workspace_members",), []),
                (("resolve", "root"), "other"), (("resolve", "nodes", 0, "features"), ["other"]),
                (("resolve", "nodes", 0, "deps", 0, "name"), "candidate" if arm == "baseline" else "baseline"),
                (("resolve", "nodes", 0, "deps", 0, "pkg"), "unknown"),
                (("packages", 0, "version"), "0.2.0"), (("packages", 0, "source"), "git+other"),
                (("packages", 1, "version"), "9.0.0"), (("packages", 1, "source"), "git+other"),
                (("packages", 1, "manifest_path"), str(self.root / "other-package/Cargo.toml")),
                (("packages", 1, "targets", 0, "kind"), ["bin"]),
                (("packages", 1, "targets", 0, "src_path"), str(self.harness / "src/main.rs")),
                (("resolve", "nodes", 1, "features"), [False]),
            ]
            for keys, replacement in cases:
                changed = copy.deepcopy(good)
                current: object = changed
                for key in keys[:-1]:
                    current = (gate._array(current, "unit path")[key] if isinstance(key, int)
                               else gate._object(current, "unit path")[key])
                key = keys[-1]
                if isinstance(key, int):
                    gate._array(current, "unit path")[key] = replacement
                else:
                    gate._object(current, "unit path")[key] = replacement
                with self.subTest(arm=arm, keys=keys), patch("html_verify_build_plan.LOCK_SHA", self.lock_sha), self.assertRaises((ValueError, KeyError)):
                    typed_producer.expected_build(self.root, self.harness, arm, changed, self.environment)

    def test_actual_artifacts_reject_identity_profile_features_paths_and_cardinality(self) -> None:
        for arm in ("baseline", "candidate"):
            expected = self.expected(arm)
            events = self.arm_events(arm)
            selected, proof = typed_producer.cargo_build_artifacts(b"\n".join(json.dumps(e).encode() for e in events), expected, self.target)
            self.assertEqual(selected, self.target / "release/krr-html-performance-harness")
            self.assertEqual(gate._object(proof["buildFinished"], "finished")["success"], True)
            cases: list[tuple[int, str, object]] = []
            for index in (0, 1):
                cases.extend([(index, "package_id", "other"), (index, "manifest_path", str(self.root / "other-package/Cargo.toml")),
                              (index, "profile", {"opt_level": "0", "test": False}),
                              (index, "profile", {"opt_level": "3", "test": True}),
                              (index, "profile", {"opt_level": "3", "test": 0}), (index, "fresh", 1),
                              (index, "features", ["wrong"]), (index, "target", []),
                              (index, "target", {"name": "wrong"})])
            cases.extend([(0, "executable", str(self.cargo)), (0, "filenames", []),
                          (0, "features", ["baseline", "candidate"]), (1, "executable", str(self.cargo)),
                          (2, "success", 1), (2, "success", False)])
            for index, field, value in cases:
                changed = copy.deepcopy(events)
                changed[index][field] = value
                with self.subTest(arm=arm, index=index, field=field), self.assertRaises((ValueError, KeyError)):
                    typed_producer.cargo_build_artifacts(b"\n".join(json.dumps(e).encode() for e in changed), expected, self.target)
            for changed in ([events[0], events[2]], [events[1], events[2]], events[:-1],
                            [*events[:-1], events[0], events[-1]], [*events[:-1], events[1], events[-1]],
                            [*events, events[-1]], [events[-1], *events[:-1]]):
                with self.subTest(arm=arm, cardinality=changed), self.assertRaises(ValueError):
                    typed_producer.cargo_build_artifacts(b"\n".join(json.dumps(e).encode() for e in changed), expected, self.target)
