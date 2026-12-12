from shared_native_coverage import run_native_coverage


if __name__ == "__main__":
    run_native_coverage("native_coverage_local_aggregate.py", prefix=("--owner", "html"))
