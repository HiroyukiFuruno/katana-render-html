from __future__ import annotations

import hashlib
from collections.abc import Mapping
from pathlib import Path

from html_verify_build_environment import _canonical_build_file
from html_verify_capacity import _parse_cargo_toml
from html_verify_contract_constants import LOCK_SHA
from html_verify_contracts import ExpectedBuild
from html_verify_fields import JsonObject
from html_verify_guard import require
from html_verify_json_fields import _array, _object, _objects, _text
from html_verify_numbers import _integer

RUNTIME_MANIFESTS = {
    "katana-render-html": Path("Cargo.toml"),
    "katana-render-runtime": Path("crates/katana-render-runtime/Cargo.toml"),
}


def _runtime_lock_packages(harness: Path, *, historical_lock: tuple[bytes, str] | None = None,
                           owner_lock: tuple[bytes, str] | None = None) -> dict[str, JsonObject]:
    require(not (historical_lock is not None and owner_lock is not None),
            "historical and owner locks cannot be combined")
    selected_lock = historical_lock if historical_lock is not None else owner_lock
    raw, checksum = selected_lock if selected_lock is not None else ((harness / "Cargo.lock").read_bytes(), LOCK_SHA)
    require(hashlib.sha256(raw).hexdigest() == checksum, "common lock pin differs")
    lock = _object(_parse_cargo_toml(raw.decode("utf8")), "common Cargo lock")
    packages = [p for p in _objects(lock["package"], "locked runtime packages")
                if p.get("name") in {"katana-render-runtime", "katana-render-html"}]
    baseline = [p for p in packages if p.get("name") == "katana-render-runtime"
                and p.get("source") == "registry+https://github.com/rust-lang/crates.io-index"
                and p.get("version") == "0.4.23"]
    candidate_names = {"katana-render-html"} if historical_lock is None else RUNTIME_MANIFESTS.keys()
    candidate = [p for p in packages if p.get("name") in candidate_names and "source" not in p]
    require(len(packages) == 2 and len(baseline) == 1 and len(candidate) == 1,
            "fixed runtime lock packages differ")
    _text(candidate[0]["version"], "locked candidate version")
    return {"baseline": baseline[0], "candidate": candidate[0]}


def expected_build(root: Path, harness: Path, arm: str, metadata: JsonObject,
                   environment: Mapping[str, str], *,
                   historical_lock: tuple[bytes, str] | None = None,
                   owner_lock: tuple[bytes, str] | None = None) -> ExpectedBuild:
    require(not (historical_lock is not None and owner_lock is not None),
            "historical and owner locks cannot be combined")
    require(_integer(metadata["version"], "metadata schema version") == 1, "metadata schema differs")
    packages = _objects(metadata["packages"], "standalone Cargo packages")
    harness_packages = [p for p in packages if p.get("manifest_path") == str(harness / "Cargo.toml")
                        and p.get("name") == "krr-html-performance-harness"]
    require(len(harness_packages) == 1, "standalone manifest identity differs")
    selected_harness = harness_packages[0]
    harness_manifest = _object(_parse_cargo_toml((harness / "Cargo.toml").read_text()), "harness manifest")
    harness_package = _object(harness_manifest["package"], "harness package")
    require(selected_harness["source"] is None
            and selected_harness.get("version") == _text(harness_package["version"], "harness version"),
            "harness package version/origin differs")
    harness_id = _text(selected_harness["id"], "harness package id")
    require(metadata["workspace_members"] == [harness_id], "standalone workspace members differ")
    ids = [_text(p["id"], "metadata package id") for p in packages]
    require(len(set(ids)) == len(ids), "duplicate metadata package id")
    resolve = _object(metadata["resolve"], "Cargo resolve")
    require(resolve["root"] == harness_id, "Cargo resolve root differs")
    nodes = _objects(resolve["nodes"], "Cargo resolve nodes")
    roots = [node for node in nodes if node.get("id") == harness_id]
    require(len(roots) == 1 and roots[0].get("features") == [arm], "Cargo arm features differ")
    dependencies = _objects(roots[0]["deps"], "harness resolved dependencies")
    arms = [dep for dep in dependencies if dep.get("name") in {"baseline", "candidate"}]
    require(len(arms) == 1 and arms[0].get("name") == arm, "Cargo resolved arm differs")
    runtime_id = _text(arms[0]["pkg"], "runtime package id")
    runtime_packages = [p for p in packages if p.get("id") == runtime_id]
    require(len(runtime_packages) == 1, "resolved runtime package missing")
    runtime = dict(runtime_packages[0])
    runtime_nodes = [node for node in nodes if node.get("id") == runtime_id]
    require(len(runtime_nodes) == 1, "resolved runtime node missing")
    runtime["resolvedFeatures"] = [_text(f, "resolved runtime feature")
                                   for f in _array(runtime_nodes[0]["features"], "resolved runtime features")]
    locked = _runtime_lock_packages(harness, historical_lock=historical_lock, owner_lock=owner_lock)[arm]
    expected_runtime_name = _text(locked["name"], "locked runtime name")
    require(runtime.get("name") == expected_runtime_name and runtime.get("version") == locked["version"],
            "runtime name/version differs from fixed lock")
    manifest = _canonical_build_file(runtime["manifest_path"], "runtime manifest")
    if arm == "baseline":
        cargo_home = Path(environment.get("CARGO_HOME", str(Path.home() / ".cargo"))).resolve()
        require(runtime.get("source") == locked["source"]
                and manifest.is_relative_to(cargo_home / "registry/src")
                and manifest.parent.name == "katana-render-runtime-0.4.23", "baseline runtime origin differs")
    else:
        require(runtime["source"] is None
                and manifest == root / RUNTIME_MANIFESTS[expected_runtime_name], "candidate runtime origin differs")
        manifest_value = _object(_parse_cargo_toml(manifest.read_text()), "candidate manifest")
        package = _object(manifest_value["package"], "candidate package")
        candidate_version = package["version"]
        if expected_runtime_name == "katana-render-runtime":
            inherited = _object(candidate_version, "candidate inherited version")
            require(inherited.get("workspace") is True, "candidate version is not inherited")
            workspace = _object(_parse_cargo_toml((root / "Cargo.toml").read_text()), "root manifest")
            workspace_package = _object(_object(workspace["workspace"], "workspace")["package"], "workspace package")
            candidate_version = workspace_package.get("version")
        require(candidate_version == locked["version"], "candidate version differs from fixed lock")
    runtime_target_name = expected_runtime_name.replace("-", "_")
    for package, name, kind, source in ((selected_harness, "krr-html-performance-harness", ["bin"], harness / "src/main.rs"),
                                        (runtime, runtime_target_name, ["lib"], manifest.parent / "src/lib.rs")):
        targets = [t for t in _objects(package["targets"], "Cargo package targets") if t.get("name") == name]
        require(len(targets) == 1 and targets[0].get("kind") == kind
                and targets[0].get("crate_types") == kind and targets[0].get("src_path") == str(source),
                "Cargo package target differs")
        _canonical_build_file(str(source), "Cargo target source")
    return ExpectedBuild(selected_harness, runtime, arm)
