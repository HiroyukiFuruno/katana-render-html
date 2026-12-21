from __future__ import annotations

import sys
from collections.abc import Iterator
from contextlib import ExitStack, contextmanager
from pathlib import Path

import html_performance_transport_scratch as transport_scratch
import verify_html_performance_evidence as gate


@contextmanager
def candidate_build_locks(root: Path) -> Iterator[None]:
    hooks = str(Path(__file__).resolve().parents[1] / "hooks")
    sys.path.insert(0, hooks)
    try:
        from shared_validation_hooks import shared_validation_hooks
    finally:
        sys.path.remove(hooks)
    with shared_validation_hooks() as shared_hooks:
        import local_review_lock

        module_path = local_review_lock.__file__
        gate.require(module_path is not None and Path(module_path).resolve(strict=True)
                     == shared_hooks / "local_review_lock.py", "shared review lock module origin differs")
        review_lock = local_review_lock.review_lock
    with ExitStack() as locks:
        lock_paths = (
            root / ".moon/cache/krr-terminal-report.lock",
            root / "tmp/quality/standalone-performance-coverage/root-nextest-producer.lock",
            root / "tmp/.managed-validation-output.html-stage90.lock",
        )
        for path in lock_paths:
            path.parent.mkdir(parents=True, exist_ok=True)
        for path in lock_paths:
            locks.enter_context(review_lock(path))
        transport_scratch.recover_transport_scratch(root / "tmp")
        yield
