from collections.abc import Iterator
from contextlib import contextmanager
from pathlib import Path
import sys


OWNER_ROOT = Path(__file__).resolve(strict=True).parents[2]


@contextmanager
def shared_validation_hooks() -> Iterator[Path]:
    hooks = OWNER_ROOT / "node_modules/katana-render-validation/scripts/hooks"
    if hooks.resolve(strict=True) != hooks or not hooks.is_dir():
        raise RuntimeError("shared validation hooks are not installed at their canonical path")
    sys.path.insert(0, str(hooks))
    try:
        yield hooks
    finally:
        sys.path.pop(0)
