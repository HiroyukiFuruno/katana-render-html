"""共通repoのプロセス観測と実行ファイル固定を、検証済みのバイトから読み込む。"""

from __future__ import annotations

import hashlib
import sys
from pathlib import Path
from types import ModuleType


def _load(name: str, sha256: str) -> ModuleType:
    root = Path(__file__).resolve().parents[2]
    path = root / "node_modules/katana-render-validation/scripts/native-process" / f"{name}.py"
    if path.resolve(strict=True) != path or not path.is_file():
        raise ValueError(f"shared native process input is not a canonical regular file: {name}")
    source = path.read_bytes()
    if hashlib.sha256(source).hexdigest() != sha256:
        raise ValueError(f"shared native process input SHA differs: {name}")
    module = ModuleType(f"katana_html_shared_{name}")
    module.__file__ = str(path)
    sys.modules[module.__name__] = module
    try:
        exec(compile(source, str(path), "exec"), vars(module))
    except BaseException:
        del sys.modules[module.__name__]
        raise
    return module


frozen_binary = _load("frozen_binary", "f1af786e65b005b7d1b7ac238455d922fd2d0bbaf456652cf95c12596161f42b")
process_proof = _load("process_proof", "aec1ee9245bde267cd224b4ff40f1221b587bf0e5a89f3a31ee9ac4d2c72ec4b")
