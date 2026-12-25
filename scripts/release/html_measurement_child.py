from __future__ import annotations

import os
import signal
import subprocess
import sys
import time
from pathlib import Path
from types import FrameType


def _lifecycle_fixture(mode: str) -> int:
    if mode not in {"exit", "nonzero", "wait", "parent", "interrupt-parent-on-term"}:
        raise ValueError("unknown lifecycle fixture mode")
    os.write(1, b"fixture stdout\n")
    os.write(2, b"fixture stderr\n")
    if mode == "parent":
        child = subprocess.Popen([sys.executable, str(Path(__file__).with_name("html_measurement_child.py").resolve()), "--lifecycle-fixture", "wait"])
        os.write(1, f"child={child.pid}\n".encode())
    elif mode == "wait":
        time.sleep(30)
    elif mode == "interrupt-parent-on-term":
        def interrupt_parent(signum: int, frame: FrameType | None) -> None:
            del signum, frame
            os.kill(os.getppid(), signal.SIGINT)
            raise SystemExit(0)

        signal.signal(signal.SIGTERM, interrupt_parent)
        os.kill(os.getppid(), signal.SIGINT)
        time.sleep(30)
    return 7 if mode == "nonzero" else 0


if __name__ == "__main__":
    if len(sys.argv) != 3 or sys.argv[1] != "--lifecycle-fixture":
        raise ValueError("lifecycle fixture arguments required")
    raise SystemExit(_lifecycle_fixture(sys.argv[2]))
