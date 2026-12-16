from pathlib import Path
import sys

from shared_validation_hooks import OWNER_ROOT, shared_validation_hooks


if __name__ == "__main__":
    with shared_validation_hooks() as hooks:
        from run_locked_command import _main

        if Path(_main.__code__.co_filename).resolve(strict=True) != hooks / "run_locked_command.py":
            raise RuntimeError("shared locked command module origin differs")
        raise SystemExit(_main(sys.argv[1:], root=OWNER_ROOT))
