from collections.abc import Iterator
from contextlib import contextmanager
from pathlib import Path
import sys
from types import ModuleType


OWNER_ROOT = Path(__file__).resolve(strict=True).parents[2]


@contextmanager
def capacity_import_path() -> Iterator[Path]:
    scripts = OWNER_ROOT / "node_modules/katana-render-validation/scripts/build"
    if scripts.resolve(strict=True) != scripts or not scripts.is_dir():
        raise RuntimeError("shared capacity guard is not installed at its canonical path")
    sys.path.insert(0, str(scripts))
    try:
        yield scripts
    finally:
        sys.path.pop(0)


def require_shared_module(scripts: Path, module: ModuleType) -> None:
    source = module.__file__
    if source is None or Path(source).resolve(strict=True) != scripts / f"{module.__name__}.py":
        raise RuntimeError(f"shared capacity module origin differs: {module.__name__}")
