from collections.abc import Iterator
from contextlib import contextmanager
from pathlib import Path
import runpy
import sys
from types import ModuleType


@contextmanager
def native_coverage_import_path() -> Iterator[Path]:
    root = Path(__file__).resolve(strict=True).parents[2]
    release = root / "node_modules/katana-render-validation/scripts/release"
    if release.resolve(strict=True) != release or not release.is_dir():
        raise RuntimeError("shared native coverage package is not installed at its canonical path")
    sys.path.insert(0, str(release))
    try:
        yield release
    finally:
        sys.path.pop(0)


def require_native_coverage_module(release: Path, module: ModuleType) -> None:
    expected = release / (module.__name__ + ".py")
    source = module.__file__
    if source is None or Path(source).resolve(strict=True) != expected:
        raise RuntimeError(f"shared native coverage module origin differs: {module.__name__}")


def run_native_coverage(script: str, *, prefix: tuple[str, ...] = ()) -> None:
    if prefix and any(argument == prefix[0] or argument.startswith(prefix[0] + "=") for argument in sys.argv[1:]):
        raise SystemExit("the HTML checkout fixes the native coverage owner")
    with native_coverage_import_path() as release:
        entry = release / script
        if entry.resolve(strict=True) != entry or not entry.is_file():
            raise RuntimeError("shared native coverage entry origin differs")
        arguments = sys.argv
        sys.argv = [arguments[0], *prefix, *arguments[1:]]
        try:
            runpy.run_path(str(entry), run_name="__main__")
        finally:
            sys.argv = arguments
