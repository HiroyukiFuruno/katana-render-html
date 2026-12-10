from shared_capacity import OWNER_ROOT, capacity_import_path, require_shared_module


if __name__ == "__main__":
    with capacity_import_path() as scripts:
        import cargo_capacity_guard as shared

        require_shared_module(scripts, shared)
        raise SystemExit(shared.main(owner_root=OWNER_ROOT))
