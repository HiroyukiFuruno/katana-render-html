"""Verify HTML evidence against GitHub or publish a measurement on the owner's Mac."""
from __future__ import annotations

import platform
import subprocess
import time
from pathlib import Path

from html_local_contract import (
    MARKER, OWNER_WORKFLOW, VISUAL_KINDS, _validate_owner_pr,
    completed_release, mac, owner_workflow_supported, scope, visual_kind_for_version,
    visual_scope, workspace_version,
)
from html_local_measurement import collect
from html_local_receipt import _payload, valid
from html_local_visual import collect_visual
import verify_html_performance_evidence as gate


def verify_from_api(repository: str, number: int, base: str, head: str, *,
                    hosted_macos: str | None = None, merge_head: str | None = None,
                    visual: bool = False, target_major: int | None = None) -> bool:
    try:
        if not owner_workflow_supported():
            return False
        token = mac.gh_token()
        def snapshot() -> tuple[str, object, object, list[object]]:
            owner = mac.canonical_owner(mac.api_request(token, "GET", f"repos/{repository}"), repository)
            pr = mac.api_request(token, "GET", f"repos/{repository}/pulls/{number}")
            if _validate_owner_pr(pr, repository, number, merge_head=merge_head) != (base, head):
                raise mac.EvidenceError("PR changed")
            compare = mac.api_request(token, "GET", f"repos/{repository}/compare/{base}...{head}")
            if not mac.base_is_merged(compare, base):
                raise mac.EvidenceError("base is not merged")
            comments = mac.read_comments_api(token, repository, number)
            return owner, pr, compare, comments
        first, second = snapshot(), snapshot()
        if mac.canonical(first) != mac.canonical(second):
            return False
        workflow_sha = mac.workflow_digest(OWNER_WORKFLOW)
        visual_kind = visual_kind_for_version(workspace_version()) if visual else None
        if visual_kind is None:
            expected_scope = scope(workflow_sha)
        else:
            expected_scope = visual_scope(workflow_sha, visual_kind)
        now = int(time.time())
        marked = [item for item in first[3] if isinstance(item, dict)
                  and isinstance(item.get("body"), str) and item["body"].startswith(MARKER)]
        if any(_payload(item) is None for item in marked):
            return False
        current = [item for item in marked if (p := _payload(item)) is not None
                   and p.get("repository") == repository and p.get("pull_request") == number
                   and p.get("base_sha") == base and p.get("head_sha") == head
                   and p.get("workflow_sha256") == workflow_sha and p.get("scope_sha256") == expected_scope
                   and (p.get("verification_kind") == visual_kind if visual else p.get("verification_kind") not in VISUAL_KINDS)
                   and not mac.is_expired_receipt(item, p, now)]
        return len(current) == 1 and valid(current[0], repository, number, base, head,
                                           workflow_sha, first[0], now, hosted_macos=hosted_macos,
                                           target_major=target_major)
    except (mac.EvidenceError, ValueError, TypeError, KeyError, OSError, RuntimeError,
            subprocess.SubprocessError):
        return False


def verify_merged_from_api(repository: str, merge_head: str, *,
                           hosted_macos: str | None = None, visual: bool = False) -> bool:
    try:
        if not owner_workflow_supported():
            return False
        token = mac.gh_token()

        def fetch(path: str) -> object:
            return mac.api_request(token, "GET", path)

        def current_binding() -> tuple[int, str, str]:
            return completed_release.verified_merged_pr_binding(
                fetch, repository, merge_head,
                workflow_path=gate.OWNER_WORKFLOW_PATH, base_ref=gate.OWNER_BASE_BRANCH,
            )

        binding = current_binding()
        if not verify_from_api(repository, *binding, hosted_macos=hosted_macos, merge_head=merge_head, visual=visual):
            return False
        return current_binding() == binding
    except (mac.EvidenceError, ValueError, TypeError, KeyError, OSError, RuntimeError,
            subprocess.SubprocessError):
        return False


def ci_reused_local_evidence(jobs: list[dict[str, object]]) -> bool:
    paired = [job for job in jobs if job.get("name") == "Native paired HTML time and RSS nonregression"]
    if len(paired) != 1:
        return False
    steps = gate._objects(paired[0].get("steps", []), "paired job steps")
    return any(step.get("name") == "Report local HTML performance evidence"
               and step.get("conclusion") == "success" for step in steps)


def require_fresh_measurement_if_local_expired(jobs: list[dict[str, object]]) -> None:
    gate.require(not ci_reused_local_evidence(jobs),
                 "local HTML performance evidence expired or changed; rerun the required CI job for fresh measurement")


def verify_for_runner(repository: str, number: int, base: str, head: str, *, visual: bool) -> bool:
    if platform.system() == "Linux":
        # 計測はApple Silicon専用。割当て前の照合ではxcode-27と同じ世代の正式証跡だけを使う。
        return not visual and verify_from_api(repository, number, base, head, target_major=27)
    return (platform.system() == "Darwin" and platform.machine() == "arm64"
            and verify_from_api(repository, number, base, head, hosted_macos=mac.macos_product_version(), visual=visual))


def main() -> int:
    import argparse
    import sys
    parser = argparse.ArgumentParser()
    parser.add_argument("--repository", required=True)
    parser.add_argument("--pr", type=int)
    parser.add_argument("--base")
    parser.add_argument("--head")
    parser.add_argument("--bundle", type=Path)
    parser.add_argument("--reuse-request", type=Path)
    parser.add_argument("--verify", action="store_true")
    parser.add_argument("--verify-merged-head")
    parser.add_argument("--publish", action="store_true")
    parser.add_argument("--visual", action="store_true")
    parser.add_argument("--visual-manifest", type=Path)
    parser.add_argument("--visual-plan", type=Path)
    args = parser.parse_args()
    try:
        if args.verify_merged_head is not None:
            if args.verify or args.publish or args.bundle or args.reuse_request or args.pr is not None or args.base or args.head or args.visual_manifest or args.visual_plan:
                raise mac.EvidenceError("invalid merged verification arguments")
            accepted = (platform.system() == "Darwin" and platform.machine() == "arm64"
                        and verify_merged_from_api(args.repository, args.verify_merged_head,
                                                   hosted_macos=mac.macos_product_version(), visual=args.visual))
            mac.output_reuse(accepted, __import__("os").environ.get("GITHUB_OUTPUT"))
            return 0
        if args.pr is None:
            raise mac.EvidenceError("PR number is required")
        if args.verify:
            if args.publish or args.bundle or args.reuse_request or args.visual_manifest or args.visual_plan or not args.base or not args.head:
                raise mac.EvidenceError("invalid verification arguments")
            accepted = verify_for_runner(args.repository, args.pr, args.base, args.head, visual=args.visual)
            mac.output_reuse(accepted, __import__("os").environ.get("GITHUB_OUTPUT"))
            return 0
        if args.visual:
            if args.bundle or args.reuse_request or args.visual_manifest is None or args.visual_plan is None:
                raise mac.EvidenceError("visual manifest and plan are required")
            payload = collect_visual(args.repository, args.pr, args.visual_manifest, args.visual_plan)
        elif args.bundle is None or args.visual_manifest is not None or args.visual_plan is not None:
            raise mac.EvidenceError("bundle is required")
        else:
            payload = collect(args.repository, args.pr, args.bundle.resolve(),
                              args.reuse_request.absolute() if args.reuse_request is not None else None)
        if args.publish:
            token = mac.gh_token()
            base = gate._text(payload.get("base_sha"), "PR base")
            head = gate._text(payload.get("head_sha"), "PR head")
            if verify_from_api(args.repository, args.pr, base, head, visual=args.visual):
                print("A fresh local HTML proof already exists")
                return 0
            comments = mac.read_comments_api(token, args.repository, args.pr)
            for comment in comments:
                if not isinstance(comment, dict) or not isinstance(comment.get("body"), str):
                    continue
                if not comment["body"].startswith(MARKER):
                    continue
                prior = _payload(comment)
                if prior is None:
                    raise mac.EvidenceError("malformed HTML evidence marker")
                if (all(prior.get(key) == payload[key] for key in
                        ("repository", "pull_request", "base_sha", "head_sha", "workflow_sha256", "scope_sha256"))
                        and not mac.is_expired_receipt(comment, prior, int(time.time()))):
                    raise mac.EvidenceError("ambiguous current HTML evidence")
            posted = mac.api_request(token, "POST", f"repos/{args.repository}/issues/{args.pr}/comments",
                                     {"body": MARKER + "\n" + mac.canonical(payload).decode()})
            user = posted.get("user") if isinstance(posted, dict) else None
            owner = mac.canonical_owner(mac.api_request(token, "GET", f"repos/{args.repository}"), args.repository)
            posted_login = user.get("login") if isinstance(user, dict) else None
            if (not isinstance(posted_login, str) or posted_login.lower() != owner.lower()
                    or posted.get("author_association") != "OWNER"
                    or not verify_from_api(args.repository, args.pr, base, head, visual=args.visual)):
                raise mac.EvidenceError("published HTML evidence was not independently verified")
        kind = "visual" if args.visual else "performance"
        print(f"Local HTML {kind} evidence validated" + (" and published" if args.publish else ""))
        return 0
    except (mac.EvidenceError, ValueError, TypeError, KeyError, OSError, RuntimeError,
            subprocess.SubprocessError) as error:
        print(f"local HTML performance evidence failed: {type(error).__name__}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
