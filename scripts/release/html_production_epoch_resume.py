from __future__ import annotations

import os
from collections.abc import Mapping
from pathlib import Path

import html_performance_epoch_reuse as epoch_reuse
import html_performance_remote_evidence as remote_evidence
import verify_html_performance_evidence as gate
from html_production_inventory import _live_checkout, file_state
from html_production_provenance_types import ArmPin
from html_production_receipts import _receipt_file_pin


def _validate_epoch_resume_contexts(
    bundle: gate.Bundle, receipt: Mapping[str, object], root: Path, head: str,
    source: gate.JsonObject, before: Mapping[str, object], end: Mapping[str, object],
    log_directory: Path, arms: Mapping[str, ArmPin], *, git_query: gate.GitQuery | None,
) -> None:
    """Authenticate the original epoch and live execution inputs, not release acceptance."""
    fields = {"schema", "epochOrigin", "liveCheckout", "systemWorkers", "workerEnvironment",
              "inputs", "registry", "cache", "cacheUnion", "scope", "config", "preference", "toolContext"}
    refs = gate._object(receipt.get("contexts"), "resume context refs")
    contexts = (bundle.json(refs["before"]), bundle.json(refs["end"]), before, end)
    for item in contexts:
        gate.require(set(item) == fields and item.get("schema") == "krr-html-performance-context-epoch-v3",
                     "resume epoch context fields differ")
    origin = gate._object(contexts[0].get("epochOrigin"), "epoch origin")
    gate.require(set(origin) == {"bundleManifest", "artifact", "head", "source", "snapshot",
                                "binarySha256", "lockSha256"}
                 and all(item.get("epochOrigin") == origin for item in contexts),
                 "resume epoch origin differs")
    manifest = gate._object(origin.get("bundleManifest"), "epoch bundle manifest")
    artifact = gate._object(origin.get("artifact"), "epoch artifact")
    gate.require(set(manifest) == {"path", "sha256"} and set(artifact) == {"path", "sha256"},
                 "resume epoch origin pins differ")
    origin_head = gate._text(origin.get("head"), "epoch head")
    fixed = remote_evidence.validate_fixed_epoch_candidate_origin_reader(
        bundle, root, manifest, artifact, origin_head, git_query=git_query)
    gate.require(receipt.get("head") == fixed.head == origin_head == head
                 and origin.get("binarySha256") == fixed.binary_sha256
                 and origin.get("lockSha256") == fixed.lock_sha256,
                 "resume epoch build identity differs")
    proof = bundle.json(artifact)
    gate.require(origin.get("source") == proof.get("sourceBeforeRef")
                 and origin.get("snapshot") == proof.get("sourceSnapshotRef")
                 and gate._object(origin.get("snapshot"), "epoch snapshot").get("sha256") == fixed.snapshot_sha256,
                 "resume epoch source pins differ")
    old_source = bundle.json(origin["source"])
    source_refs = gate._object(receipt.get("source"), "resume source refs")
    gate.require(bundle.json(source_refs["before"]) == old_source == source,
                 "resume epoch source differs")
    for key in ("systemWorkers", "workerEnvironment", "inputs", "scope", "config", "preference", "toolContext"):
        gate.require(all(item.get(key) == contexts[0].get(key) for item in contexts),
                     "resume epoch " + key + " differs")
    for item in gate._objects(end.get("inputs"), "resume epoch inputs"):
        path = Path(gate._text(item.get("path"), "resume epoch input path"))
        gate.require(file_state(path) == item, "resume epoch input bytes differ")
    for item in contexts:
        gate.require(item.get("cacheUnion") == {"registry": item.get("registry"), "target": item.get("cache")},
                     "resume epoch cache union differs")
    live = gate._object(end.get("liveCheckout"), "live checkout")
    gate.require(_live_checkout(root, log_directory) == live,
                 "resume live checkout differs")
    fixed_context_ref = _receipt_file_pin(receipt.get("epochContextRef"), "resume epoch context")
    fixed_context = bundle.json(fixed_context_ref)
    gate.require(fixed_context.get("schema") == "krr-html-performance-fixed-epoch-context-v1"
                 and fixed_context.get("source") == old_source
                 and fixed_context.get("inputs") == contexts[0].get("inputs")
                 and fixed_context.get("toolContext") == contexts[0].get("toolContext"),
                 "resume fixed epoch context differs")
    program_source = gate._object(fixed_context.get("programSource"), "resume program source")
    program_head = gate._text(program_source.get("head"), "resume program source HEAD")
    program = gate._v3_program_source(root, fixed_context, [dict(item) for item in contexts],
                                      git_query=git_query, memory_policy_version="html-memory-v4")
    from html_performance_source_reuse import _modes
    tree = gate._git_output(root, ("ls-tree", "-r", "-z", program_head), git_query=git_query)
    gate.require(isinstance(tree, bytes), "resume epoch Git tree differs")
    if not isinstance(tree, bytes):
        raise ValueError("resume epoch Git tree differs")
    modes = _modes(tree)
    for name in program:
        mode = (root / name).stat().st_mode
        gate.require(modes.get(name) == ("100755" if mode & 0o111 else "100644"),
                     "resume measurement program mode differs")
    workers = gate._object(end.get("systemWorkers"), "epoch workers")
    gate.require(set(workers) == {"baseline", "candidate"}, "resume worker roles differ")
    tool = gate._object(end.get("toolContext"), "epoch tool context")
    gate.require("candidate" in arms and len(arms) == 2, "resume epoch arm roles differ")
    baseline_arms = [arm for name, arm in arms.items() if name != "candidate"]
    gate.require(len(baseline_arms) == 1, "resume epoch baseline arm differs")
    for role in ("baseline", "candidate"):
        observed = gate._object(workers.get(role), "epoch worker observation")
        pin = gate._object(observed.get("worker"), "epoch worker pin")
        arm = arms["candidate"] if role == "candidate" else baseline_arms[0]
        gate.require(pin.get("sha256") == arm["binary_sha256"], "resume worker arm differs")
        gate.require(epoch_reuse.observe_system_only_worker(pin, tool, dict(os.environ)) == observed,
                     "resume worker observation differs")
        if role == "candidate":
            gate.require(pin == proof.get("frozenBinary") and pin.get("sha256") == fixed.binary_sha256,
                         "resume candidate worker differs")
    gate.require(_live_checkout(root, log_directory) == live, "resume checkout changed during validation")
