from __future__ import annotations

import subprocess

from html_measurement_fixture_guard import GuardFixture


class BuildConfigurationTest(GuardFixture):
    def test_selected_configuration_and_environment_drift_reject_before_guard(self) -> None:
        selected = self.harness / ".cargo/config.toml"
        selected.parent.mkdir()
        for content in ('[build]\ntarget="other"', 'include="other.toml"', '[unstable]\nx=true'):
            selected.write_text(content)
            with self.subTest(content=content), self.assertRaises(RuntimeError):
                self.invoke()
            self.assertFalse(self.commands)
        selected.write_text("[build]\n")
        with self.assertRaises((ValueError, RuntimeError)):
            self.invoke(mutation=lambda: selected.write_text('[build]\ntarget="changed"'))
        self.assertEqual(len(self.commands), 1)
        self.commands.clear()
        selected.write_text("[build]\n")
        for name, value in (("CARGO_BUILD_TARGET", "other"), ("CARGO_CAPACITY_FACTOR", "3")):
            self.environment[name] = value
            with self.subTest(environment=name), self.assertRaises((ValueError, RuntimeError)):
                self.invoke()
            self.assertFalse(self.commands)
            self.environment.pop(name)

    def test_guard_failure_and_registry_change_propagate_before_next_stage(self) -> None:
        with self.assertRaises(subprocess.CalledProcessError) as rejected:
            self.invoke(guard_exit=2)
        self.assertEqual(rejected.exception.returncode, 2)
        self.assertEqual(len(self.commands), 4)
        self.commands.clear()
        with self.assertRaisesRegex(ValueError, "SHA256 differs"):
            self.invoke(mutation=lambda: self.registry.write_bytes(b"changed registry"))
        self.assertEqual(len(self.commands), 3)

    def test_canonical_build_admission_retains_pins_and_stops_cargo_when_rejected(self) -> None:
        canonical = self.root / "tmp/.cargo-capacity-guard-v2.json"
        canonical.parent.mkdir(exist_ok=True)
        canonical.write_bytes(self.state.read_bytes())
        self.state = canonical
        self.rebind()
        with self.assertRaises(subprocess.CalledProcessError) as rejected:
            self.invoke(admission_exit=1)
        self.assertEqual(rejected.exception.returncode, 1)
        self.assertEqual(len(self.commands), 4)
        rejected_admission = self.commands.pop()
        self.assertFalse((self.root / "tmp/builds/baseline").exists())
        self.commands.clear()
        self.invoke()
        admission, build = self.commands[3:5]
        expected = build[:build.index("--")]
        expected[expected.index("--target-dir")] = "--target"
        self.assertEqual(admission, [*expected, "--require-capacity"])
        self.assertEqual(admission, rejected_admission)
