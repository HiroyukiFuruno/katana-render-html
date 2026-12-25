"""Keep the publication workflow on the same revision as the validation tools."""
from __future__ import annotations

import json
import re
import sys
from pathlib import Path

_ACTION = b"yukiyukiyukihiro/katana-render-validation/.github/actions/publish-crates"
_PACKAGE_PREFIX = b"github:yukiyukiyukihiro/katana-render-validation#"
_SHA = re.compile(r"[0-9a-f]{40}\Z")


def _json_object(pairs: list[tuple[str, object]]) -> dict[str, object]:
    result: dict[str, object] = {}
    for key, value in pairs:
        if key in result:
            raise ValueError(f"duplicate package key: {key}")
        result[key] = value
    return result


def _validate_package(package: bytes, revision: str) -> None:
    expected = _PACKAGE_PREFIX.decode() + revision
    if package.count(_PACKAGE_PREFIX) != 1:
        raise ValueError("package has ambiguous validation dependency references")
    try:
        data = json.loads(package.decode("utf-8"), object_pairs_hook=_json_object)
    except (UnicodeDecodeError, json.JSONDecodeError) as exc:
        raise ValueError("package.json is not valid JSON") from exc
    if not isinstance(data, dict):
        raise ValueError("package.json must be an object")
    dependencies = data.get("devDependencies")
    if not isinstance(dependencies, dict) or dependencies.get("katana-render-validation") != expected:
        raise ValueError("katana-render-validation must point to the requested revision")


def align_action(workflow: bytes, package: bytes, revision: str) -> bytes:
    """Return workflow with its sole owned action pin aligned to ``revision``."""
    if _SHA.fullmatch(revision) is None:
        raise ValueError("revision must be a 40-character lowercase SHA")
    _validate_package(package, revision)
    if workflow.count(_ACTION) != 1:
        raise ValueError("workflow has ambiguous validation action references")
    pattern = re.compile(
        rb"(?m)^([ \t]*- uses: " + re.escape(_ACTION) + rb"@)([0-9a-f]{40})([ \t]*)(\r?\n|$)"
    )
    matches = list(pattern.finditer(workflow))
    if len(matches) != 1:
        raise ValueError("workflow must contain one exact standalone validation action")
    match = matches[0]
    return workflow[:match.start(2)] + revision.encode("ascii") + workflow[match.end(2):]


def update(root: Path, revision: str) -> None:
    """Synchronize the two fixed HTML release files without following symlinks."""
    root = root.resolve(strict=True)
    workflow_path = root / ".github/workflows/publish-crates.yml"
    package_path = root / "package.json"
    paths = (workflow_path, package_path)
    if any(path.is_symlink() or path.resolve() != path for path in paths):
        raise ValueError("fixed update paths must not be symlinks")
    workflow = workflow_path.read_bytes()
    package = package_path.read_bytes()
    updated = align_action(workflow, package, revision)
    if updated != workflow:
        if workflow_path.resolve() != workflow_path:
            raise ValueError("workflow path became a symlink")
        workflow_path.write_bytes(updated)


def main(argv: list[str] | None = None) -> None:
    args = sys.argv[1:] if argv is None else argv
    if len(args) != 1 or _SHA.fullmatch(args[0]) is None:
        raise ValueError("usage: update_html_validation.py <40-char-lowercase-sha>")
    update(Path(__file__).resolve().parents[2], args[0])


if __name__ == "__main__":
    main()
