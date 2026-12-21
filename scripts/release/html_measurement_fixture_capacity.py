from __future__ import annotations

import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import html_performance_host_load_validation as load_validation
import produce_html_performance_evidence as typed_producer
import verify_html_performance_evidence as gate
from cargo_capacity_guard_state import REFERENCE_BASELINE_BYTES


class CapacityFixture(unittest.TestCase):
    def setUp(self) -> None:
        guard = patch.object(load_validation, "require_html_owner_cpu_observer_sources")
        guard.start()
        self.addCleanup(guard.stop)
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.root = Path(temporary.name).resolve()
        self.harness = self.root / gate.HARNESS_ROOT
        self.harness.mkdir(parents=True)
        self.target = self.root / "target"
        (self.target / "release").mkdir(parents=True)
        self.home = self.root / "home"
        self.home.mkdir()
        self.cargo = self.root / "cargo"
        self.cargo.write_bytes(b"unit executable")
        self.cargo.chmod(0o555)
        self.environment = {"PATH": str(self.root), "CARGO_HOME": str(self.home), "CARGO_CAPACITY_FACTOR": "2"}
        self.state = self.root / "state.json"
        self.saved: dict[str, object] = {
            "target": str(self.target), "baseline_bytes": REFERENCE_BASELINE_BYTES,
            "factor": 2, "metric": "unique-inode-allocated-bytes", "metric_version": 1,
        }
        self.registry = self.root / "refs.json"
        self.references = []
        for index in range(40):
            path = self.root / f"ref-{index}"
            path.write_bytes(str(index).encode())
            info = path.stat()
            self.references.append({"path": str(path), "sha256": gate.sha256(path), "size": info.st_size,
                                    "dev": info.st_dev, "ino": info.st_ino, "mode": info.st_mode})
        extra = self.root / "ref-40"
        extra.write_bytes(b"extra")
        extra_info = extra.stat()
        self.extra_reference = {"path": str(extra), "sha256": gate.sha256(extra), "size": extra_info.st_size,
                                "dev": extra_info.st_dev, "ino": extra_info.st_ino, "mode": extra_info.st_mode}
        self.write_registry(self.references)
        self.document = self.root / "binding.json"
        self.source_records: gate.SourceRecords = {}
        for path in (self.harness / "Cargo.toml", self.harness / "Cargo.lock",
                     self.root / "scripts/build/cargo_capacity_guard.py",
                     self.root / "scripts/build/shared_capacity.py", self.root / "bun.lock"):
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(b"unit committed source")
            self.source_records[str(path.relative_to(self.root))] = (gate.sha256(path), path.stat().st_size)
        files = {
            self.harness / "Cargo.toml": '[package]\nname="krr-html-performance-harness"\nversion="0.1.0"\n',
            self.harness / "Cargo.lock": '[[package]]\nname="katana-render-runtime"\nversion="0.4.23"\nsource="registry+https://github.com/rust-lang/crates.io-index"\n[[package]]\nname="katana-render-html"\nversion="0.4.24"\n',
            self.harness / "src/main.rs": "fn main() {}",
            self.root / "Cargo.toml": '[package]\nname="katana-render-html"\nversion="0.4.24"\n',
            self.root / "src/lib.rs": "pub fn unit() {}",
            self.home / "registry/src/unit/katana-render-runtime-0.4.23/Cargo.toml": "unit registry manifest",
            self.home / "registry/src/unit/katana-render-runtime-0.4.23/src/lib.rs": "pub fn baseline_unit() {}",
        }
        for path, content in files.items():
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(content)
            if path.is_relative_to(self.root):
                self.source_records[str(path.relative_to(self.root))] = (gate.sha256(path), path.stat().st_size)
        (self.target / "release/krr-html-performance-harness").write_bytes(b"unit binary")
        self.lock_sha = gate.sha256(self.harness / "Cargo.lock")
        self.metadata: dict[str, object] = self.arm_metadata("baseline")
        self.commands: list[list[str]] = []
        self.environments: list[dict[str, str]] = []
        self.rebind()

    def arm_metadata(self, arm: str) -> gate.JsonObject:
        runtime_manifest = (self.home / "registry/src/unit/katana-render-runtime-0.4.23/Cargo.toml"
                            if arm == "baseline" else self.root / "Cargo.toml")
        harness_id = "path+" + self.harness.as_uri() + "#0.1.0"
        runtime_id = ("registry+https://github.com/rust-lang/crates.io-index#katana-render-runtime@0.4.23"
                      if arm == "baseline" else "path+" + runtime_manifest.parent.as_uri() + "#0.4.24")
        harness: gate.JsonObject = {"id": harness_id, "manifest_path": str(self.harness / "Cargo.toml"),
            "name": "krr-html-performance-harness", "version": "0.1.0", "source": None,
            "targets": [{"name": "krr-html-performance-harness", "kind": ["bin"], "crate_types": ["bin"],
                         "src_path": str(self.harness / "src/main.rs")}]}
        runtime: gate.JsonObject = {"id": runtime_id, "manifest_path": str(runtime_manifest),
            "name": "katana-render-runtime" if arm == "baseline" else "katana-render-html",
            "version": "0.4.23" if arm == "baseline" else "0.4.24",
            "source": "registry+https://github.com/rust-lang/crates.io-index" if arm == "baseline" else None,
            "targets": [{"name": "katana_render_runtime" if arm == "baseline" else "katana_render_html", "kind": ["lib"], "crate_types": ["lib"],
                         "src_path": str(runtime_manifest.parent / "src/lib.rs")}]}
        return {"version": 1, "workspace_members": [harness_id],
                "workspace_root": str(self.harness), "target_directory": str(self.target),
                "packages": [harness, runtime], "resolve": {"root": harness_id,
                    "nodes": [{"id": harness_id, "features": [arm], "deps": [{"name": arm, "pkg": runtime_id}]},
                              {"id": runtime_id, "features": ["default"]}]}}

    def arm_events(self, arm: str) -> list[gate.JsonObject]:
        metadata = self.arm_metadata(arm)
        packages = gate._objects(metadata["packages"], "unit packages")
        events: list[gate.JsonObject] = []
        for package in packages:
            target = gate._objects(package["targets"], "unit targets")[0]
            executable = str(self.target / "release/krr-html-performance-harness") if target["kind"] == ["bin"] else None
            events.append({"reason": "compiler-artifact", "package_id": package["id"],
                           "manifest_path": package["manifest_path"], "target": target,
                           "profile": {"opt_level": "3", "test": False}, "fresh": True,
                           "features": [arm] if executable else ["default"],
                           "filenames": [executable] if executable else [], "executable": executable})
        return [*events, {"reason": "build-finished", "success": True}]

    def rebind(self) -> None:
        self.state.write_text(json.dumps(self.saved))
        self.document.write_text(json.dumps({
            "schema": "krr-html-performance-capacity-binding-v1",
            "state": {"path": str(self.state), "sha256": gate.sha256(self.state)},
            "protectedRegistry": {"path": str(self.registry), "sha256": gate.sha256(self.registry)},
        }))

    def write_registry(self, references: list[dict[str, object]], *, physical_count: int | None = None,
                       schema: str = "krr-protected-refs-successor-v1") -> None:
        self.registry.write_text(json.dumps({"schema": schema,
            "physicalRefCount": len(references) if physical_count is None else physical_count,
            "refs": references}))

    def binding(self) -> typed_producer.CapacityBinding:
        return typed_producer.load_capacity_binding(self.root, self.document, gate.sha256(self.document))

    def expected(self, arm: str = "baseline") -> typed_producer.ExpectedBuild:
        with patch("html_verify_build_plan.LOCK_SHA", self.lock_sha):
            return typed_producer.expected_build(self.root, self.harness, arm, self.arm_metadata(arm), self.environment)
