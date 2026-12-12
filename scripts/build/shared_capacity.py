from collections.abc import Iterator
from contextlib import contextmanager
import hashlib
import importlib
from pathlib import Path
import sys
from types import FunctionType, ModuleType


OWNER_ROOT = Path(__file__).resolve(strict=True).parents[2]
CAPACITY_SOURCE_SHA256 = {
    "cargo_capacity_guard.py": "79717faddc9bfa1817beeb789b2f76d0e586b8eb349300db52b98b83be891508",
    "cargo_capacity_guard_lock.py": "71b4c64e5ffbdcbc9693a4b701be0ef65975fdd07cb3c2b25113bf55877ff893",
    "cargo_capacity_guard_records.py": "e77a91e0ae6f62b8f202d289612d2ae50d482bfe15b941b03c4f5f3c0d92bc40",
    "cargo_capacity_guard_state.py": "161e0a472be33bc01e1e7bf488995fbd6280ef2df2bebc67ad854ce288834dcd",
}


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


def require_capacity_sources() -> None:
    with capacity_import_path() as scripts:
        for filename, digest in CAPACITY_SOURCE_SHA256.items():
            path = scripts / filename
            if path.resolve(strict=True) != path or not path.is_file():
                raise RuntimeError(f"shared capacity input is not a canonical regular file: {filename}")
            with path.open("rb") as source:
                if hashlib.file_digest(source, "sha256").hexdigest() != digest:
                    raise RuntimeError(f"shared capacity input SHA differs: {filename}")


def load_shared_capacity_module(name: str) -> ModuleType:
    require_capacity_sources()
    with capacity_import_path() as scripts:
        module = importlib.import_module(name)
        require_shared_module(scripts, module)
        return module


def parse_cargo_toml(text: str) -> object:
    release = OWNER_ROOT / "node_modules/katana-render-validation/scripts/release"
    path = release / "toml_loader.py"
    if path.resolve(strict=True) != path or not path.is_file():
        raise ImportError("shared Cargo TOML parser is not a canonical regular file")
    with path.open("rb") as source:
        if hashlib.file_digest(source, "sha256").hexdigest() != "b6094de28c11fe0808168243e29eea94bdc9014f7d380311b12817e5eac0eac4":
            raise ImportError("shared Cargo TOML parser SHA differs")
    sys.path.insert(0, str(release))
    try:
        import toml_loader
    finally:
        sys.path.pop(0)
    factory = vars(toml_loader).get("load_toml_parser")
    if not isinstance(factory, FunctionType) or Path(factory.__code__.co_filename).resolve() != path:
        raise ImportError("shared Cargo TOML parser origin differs")
    return factory().loads(text)
