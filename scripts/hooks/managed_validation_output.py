from pathlib import Path

from shared_validation_hooks import OWNER_ROOT, shared_validation_hooks


if __name__ == "__main__":
    with shared_validation_hooks() as hooks:
        from managed_validation_output import main

        if Path(main.__code__.co_filename).resolve(strict=True) != hooks / "managed_validation_output.py":
            raise RuntimeError("shared managed output module origin differs")
        raise SystemExit(main(root=OWNER_ROOT))
