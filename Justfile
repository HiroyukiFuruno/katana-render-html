set shell := ["bash", "-uc"]

REPO_ROOT := justfile_directory()
RTK := env_var_or_default("RTK", `command -v rtk 2> /dev/null || true`)
RTK_PROXY_CMD := if RTK == "" { "" } else { RTK + " proxy " }
JOBS := env_var_or_default("JOBS", "2")
export CARGO_BUILD_JOBS := JOBS
export __CARGO_TEMPORARY_BUILD_DIR_NEW_LAYOUT_OPT_OUT := "1"
export RUSTFLAGS := env_var_or_default("RUSTFLAGS", "-D warnings")
export TEST_THREADS := env_var_or_default("TEST_THREADS", "2")
TEST_THREAD_ARGS := if TEST_THREADS == "" { "" } else { " -- --test-threads=" + TEST_THREADS }
HTML84_CARGO := if RTK == "" { "cargo" } else { RTK + " proxy cargo" }
CARGO := env_var_or_default("CARGO", RTK_PROXY_CMD + "cargo")
HTML_PROBE_BIN := REPO_ROOT + "/target/release/examples/html_fidelity_probe" + if os() == "windows" { ".exe" } else { "" }
HTML_INTERACTION_REPORT := env_var_or_default("HTML_INTERACTION_REPORT", REPO_ROOT + "/tmp/html-interaction-suite/krr.json")
HTML_INTERACTION_OUTPUT := env_var_or_default("HTML_INTERACTION_OUTPUT", REPO_ROOT + "/tmp/html-interaction-suite/chrome")
HTML_PERFORMANCE_SCIPY_VERSION := "1.18.1"
HTML_PERFORMANCE_SCIPY_ENV := "KRR_HTML_PERFORMANCE_SCIPY_VERSION=" + HTML_PERFORMANCE_SCIPY_VERSION
HTML_PERFORMANCE_REPLAY_PATH := env_var_or_default("KRR_HTML_PERFORMANCE_REPLAY_ENVIRONMENT_PATH", "")
HTML_PERFORMANCE_REPLAY_SHA256 := env_var_or_default("KRR_HTML_PERFORMANCE_REPLAY_ENVIRONMENT_SHA256", "")
HTML_PERFORMANCE_REPLAY_ARGS := if HTML_PERFORMANCE_REPLAY_PATH + HTML_PERFORMANCE_REPLAY_SHA256 == "" { "" } else { "--replay-launch-environment " + quote(HTML_PERFORMANCE_REPLAY_PATH) + " --replay-launch-environment-sha256 " + quote(HTML_PERFORMANCE_REPLAY_SHA256) + " " }
HTML_PERFORMANCE_PYTHON_REQUIREMENTS := REPO_ROOT + "/scripts/release/html-performance-requirements.lock"
COVERAGE_TEST_ONLY_IGNORE_FILENAME_REGEX := "(^|[/\\\\])scripts[/\\\\]html[/\\\\]performance-harness[/\\\\]src[/\\\\]([^/\\\\]+[/\\\\])*[^/\\\\]+(_tests|_test_support)\\.rs$"

# 固定KRRのlock/pin検査。requirementsと明示pinの同期を変更しない。
html-performance-lock-pin-check:
    python3 -m unittest discover -s scripts/release -p verify_html_performance_evidence_test.py -k test_current_harness_lock_matches_explicit_pin --failfast

# 所有する依存を更新し、公開済みの描画クレートとの版契約を維持する。
update:
    #!/usr/bin/env bash
    set -euo pipefail
    rustup update stable
    node_version="$(curl --fail --silent --show-error --location --max-time 60 https://nodejs.org/dist/index.json |
      python3 -c '
    import json, re, sys
    releases = (entry["version"][1:] for entry in json.load(sys.stdin))
    stable = (version for version in releases if re.fullmatch(r"[0-9]+\.[0-9]+\.[0-9]+", version))
    print(max(stable, key=lambda version: tuple(map(int, version.split(".")))))
    ')"
    if [[ "$(node --version)" != "v$node_version" ]]; then
      [[ "$(npm exec --yes --package="node@$node_version" -- node --version)" == "v$node_version" ]]
    fi
    {{CARGO}} +stable upgrade --incompatible allow --pinned allow \
      --exclude katana-js-runtime --exclude katana-render-contract \
      --exclude katana-render-support --exclude katana-svg-engine --exclude katana-diagram-bridge \
      --exclude html5ever --exclude markup5ever
    {{CARGO}} +stable upgrade --incompatible allow --package html5ever --package markup5ever
    {{CARGO}} +stable update
    bun update --latest '!katana-render-validation'
    bun install --frozen-lockfile
    printf '%s\n' "$node_version" > .node-version

# 固定元から移管された依存の同一性と、現HEADのハーネスロックを照合する。
html-performance-owner-lock-check:
    #!/usr/bin/env bash
    set -euo pipefail
    repo={{quote(REPO_ROOT)}}
    reference=805d199265c015b515af11f3e5db640a59203d04
    if ! git --no-replace-objects cat-file -e "$reference^{commit}" 2>/dev/null; then
      GIT_TERMINAL_PROMPT=0 git fetch --no-tags --no-recurse-submodules --no-write-fetch-head \
        https://github.com/HiroyukiFuruno/katana-render-runtime.git \
        "$reference:refs/katana/html-split-source" >&2
    fi
    python3 -B scripts/release/html_performance_owner_lock.py --repo "$repo"

browser-install:
    @if [[ "$(uname -s)" == "Linux" ]]; then bunx playwright install --with-deps chromium; else bunx playwright install chromium; fi

# HTMLが所有するparser runtimeの生成結果を、固定済みの資産とバイト単位で照合する。
runtime-bundle-check:
    bun scripts/runtime-bundles/parser-body-onload-generation.ts --check

html-validation-script-tests:
    mkdir -p tmp
    bun test --path-ignore-patterns 'tmp/**' \
      ./scripts/html/writing-mode-evidence_test.ts \
      ./scripts/html/reference-capture_test.ts ./scripts/html/fidelity-suite_test.ts \
      ./scripts/html/scroll-coverage_test.ts ./scripts/html/performance-history_test.ts \
      ./scripts/html/toc-fidelity_test.ts ./scripts/html/interaction-suite_test.ts \
      ./scripts/html/visual-state-fidelity_test.ts ./scripts/html/dynamic-fidelity_test.ts \
      ./scripts/html/interim-feature-results_test.ts ./scripts/html/stage-score_test.ts \
      ./scripts/html/stage-score-suite_test.ts ./scripts/html/catalog-font-equivalence_test.ts \
      ./scripts/html/chromium-font-trace_test.ts ./scripts/html/catalog-capture-producer-context_test.ts \
      ./scripts/html/anonymized-fixture_test.ts ./scripts/html/actual-svg-font-request_test.ts \
      ./scripts/html/compare-toc-evidence_test.ts ./src/renderer/backends/html_runtime/dom_bootstrap_test.js \
      ./scripts/runtime-bundles/parser-body-onload-generation.test.ts

html-interaction-check:
    mkdir -p "$(dirname '{{HTML_INTERACTION_REPORT}}')" "{{HTML_INTERACTION_OUTPUT}}"
    KRR_HTML_INTERACTION_REPORT="{{HTML_INTERACTION_REPORT}}" {{CARGO}} test --release --locked -p katana-render-html --lib interaction_state_is_derived_from_the_runtime_snapshot -- --nocapture
    bun scripts/html/interaction-suite.ts --html "{{REPO_ROOT}}/tests/fixtures/html/interaction-fidelity.html" --krr-report "{{HTML_INTERACTION_REPORT}}" --output "{{HTML_INTERACTION_OUTPUT}}" --max-performance-ms 3000
    @echo "HTML interaction evidence completed; the final 99-point visual and performance gates still apply."

capacity-admission:
    @set -euo pipefail; \
      if [[ ! -e "{{REPO_ROOT}}/tmp/.cargo-capacity-guard-v2.json" ]]; then \
        python3 scripts/build/initialize_ci_capacity_state.py --root "{{REPO_ROOT}}" --repository-reference >&2; \
      fi; \
      python3 scripts/build/cargo_capacity_guard.py --root "{{REPO_ROOT}}" --target "{{REPO_ROOT}}/target" --state "{{REPO_ROOT}}/tmp/.cargo-capacity-guard-v2.json" --require-capacity --print-json

# stage90の84条件catalogをChrome/font observer付きで作成する。
html-performance-catalog-captures output_root prior_observation='' prior_finalized='' chrome_executable='' chrome_sha256='' font_observer='false' diagnostic_conditions='':
    @set -euo pipefail; root={{quote(output_root)}}; retention=(); if [[ -n {{quote(prior_observation)}} || -n {{quote(diagnostic_conditions)}} ]]; then retention+=(--keep-previous); fi; python3 scripts/hooks/managed_validation_output.py --family html-stage90 --output "$root" ${retention[@]+"${retention[@]}"} -- just html-performance-catalog-captures-owned "$root" {{quote(prior_observation)}} {{quote(prior_finalized)}} {{quote(chrome_executable)}} {{quote(chrome_sha256)}} {{quote(font_observer)}} {{quote(diagnostic_conditions)}}

[private]
html-performance-catalog-captures-owned output_root prior_observation='' prior_finalized='' chrome_executable='' chrome_sha256='' font_observer='false' diagnostic_conditions='':
    @set -euo pipefail; \
      output_relative={{quote(output_root)}}; \
      prior_observation={{quote(prior_observation)}}; \
      prior_finalized={{quote(prior_finalized)}}; \
      chrome_executable={{quote(chrome_executable)}}; \
      chrome_sha256={{quote(chrome_sha256)}}; \
      font_observer={{quote(font_observer)}}; \
      diagnostic_conditions={{quote(diagnostic_conditions)}}; \
      if [[ "$font_observer" != true && "$font_observer" != false ]]; then echo "font observer must be true or false" >&2; exit 2; fi; \
      if [[ -n "$chrome_executable" || -n "$chrome_sha256" ]]; then \
        if [[ "$chrome_executable" != /* || ! -f "$chrome_executable" || ! "$chrome_sha256" =~ ^[a-f0-9]{64}$ ]]; then echo "Chrome requires an absolute executable path and SHA-256 pin" >&2; exit 2; fi; \
      elif [[ "$font_observer" == true ]]; then echo "font observer requires a pinned Chrome executable" >&2; exit 2; fi; \
      if [[ -n "$prior_observation" || -n "$prior_finalized" ]]; then \
        if [[ -z "$prior_observation" || -z "$prior_finalized" || ! -f "$prior_observation" || ! -f "$prior_finalized" || -L "$prior_observation" || -L "$prior_finalized" ]]; then echo "resume requires both regular prior observation and finalized manifests" >&2; exit 2; fi; \
      fi; \
      if [[ -n "$diagnostic_conditions" && ( "$font_observer" != true || -n "$prior_observation" ) ]]; then echo "selected condition diagnostics require a pinned observer and a fresh capture" >&2; exit 2; fi; \
      if [[ ! "$output_relative" =~ ^tmp/html-performance-stage90/[A-Za-z0-9][A-Za-z0-9._-]*$ ]]; then echo "output root must be tmp/html-performance-stage90/<run-id>" >&2; exit 2; fi; \
      run_root={{quote(REPO_ROOT)}}/"$output_relative"; \
      tmp_root={{quote(REPO_ROOT + "/tmp")}}; \
      stage_root={{quote(REPO_ROOT + "/tmp/html-performance-stage90")}}; \
      if [[ -L "$tmp_root" || -L "$stage_root" ]]; then echo "refusing symlinked HTML stage90 output parent" >&2; exit 1; fi; \
      if [[ -e "$tmp_root" && ! -d "$tmp_root" || -e "$stage_root" && ! -d "$stage_root" ]]; then echo "HTML stage90 output parent is not a directory" >&2; exit 1; fi; \
      if [[ -e "$run_root" || -L "$run_root" ]]; then echo "refusing existing HTML stage90 output root: $run_root" >&2; exit 1; fi; \
      if [[ ! -e "$tmp_root" ]]; then mkdir "$tmp_root"; fi; \
      if [[ -L "$tmp_root" || ! -d "$tmp_root" ]]; then echo "HTML stage90 tmp root changed during creation" >&2; exit 1; fi; \
      if [[ ! -e "$stage_root" ]]; then mkdir "$stage_root"; fi; \
      if [[ -L "$stage_root" || ! -d "$stage_root" || -e "$run_root" || -L "$run_root" ]]; then echo "HTML stage90 output path changed during creation" >&2; exit 1; fi; \
      mkdir "$run_root"; \
      bun scripts/html/fidelity-acceptance-cli.ts catalog-stage90-plan "$run_root/plan.json"; \
      just capacity-admission; \
      python3 scripts/build/cargo_capacity_guard.py --root {{quote(REPO_ROOT)}} --target {{quote(REPO_ROOT + "/target")}} --state {{quote(REPO_ROOT + "/tmp/.cargo-capacity-guard-v2.json")}} -- {{HTML84_CARGO}} test --release -p katana-render-html --lib --no-run --locked --message-format=json > "$run_root/test-build.jsonl"; \
      if [[ -n "$diagnostic_conditions" ]]; then \
        read -r -a selected <<< "$diagnostic_conditions"; \
        bun scripts/html/fidelity-acceptance-cli.ts catalog-stage90-diagnostic-capture "$run_root/test-build.jsonl" "$run_root/plan.json" "$run_root/captures" --diagnostic-conditions "${selected[@]}" --chrome-executable "$chrome_executable" --chrome-executable-sha256 "$chrome_sha256" --font-observer; \
        test -s "$run_root/captures/catalog-stage90-diagnostic-captures.json"; \
        exit; \
      fi; \
      capture_args=(catalog-stage90-capture "$run_root/test-build.jsonl" "$run_root/plan.json" "$run_root/captures"); \
      if [[ -n "$prior_observation" ]]; then capture_args+=("$prior_observation" "$prior_finalized"); fi; \
      if [[ -n "$chrome_executable" ]]; then capture_args+=(--chrome-executable "$chrome_executable" --chrome-executable-sha256 "$chrome_sha256"); fi; \
      if [[ "$font_observer" == true ]]; then capture_args+=(--font-observer); fi; \
      bun scripts/html/fidelity-acceptance-cli.ts "${capture_args[@]}"; \
      test -s "$run_root/captures/catalog-stage90-captures.json"

# stage90 manifestから84条件をproducerへ渡す。引数と閾値は固定元を維持する。
html-performance-evidence-produce catalog_manifest max_conditions='' condition_id='' resume_batch='' capture_launch_env='' reference_mode='fixed':
    @set -euo pipefail; \
      manifest={{quote(catalog_manifest)}}; \
      if [[ ! -f "$manifest" || -L "$manifest" ]]; then echo "catalog stage90 capture manifest is missing or not a regular file: $manifest" >&2; exit 2; fi; \
      report_path={{quote(HTML_INTERACTION_REPORT)}}; \
      if [[ "${GITHUB_ACTIONS:-}" == true ]]; then \
        binding_path="{{REPO_ROOT}}/tmp/html-performance-capacity/binding.json"; \
        binding_sha256="$(python3 scripts/build/initialize_ci_capacity_state.py --root "{{REPO_ROOT}}" --interaction-report "$report_path")"; \
        capacity_args=(--capacity-binding "$binding_path" --capacity-binding-sha256 "$binding_sha256"); \
      else \
        capacity_args=(--interaction-report "$report_path"); \
      fi; \
      batch_args=(); \
      max_conditions={{quote(max_conditions)}}; \
      condition_id={{quote(condition_id)}}; \
      resume_batch={{quote(resume_batch)}}; \
      capture_launch_env={{quote(capture_launch_env)}}; \
      reference_mode={{quote(reference_mode)}}; \
      if [[ "$reference_mode" == fixed ]]; then batch_args+=(--fixed-reference); \
      elif [[ "$reference_mode" != paired ]]; then echo 'invalid performance reference mode' >&2; exit 2; fi; \
      if [[ -n "$max_conditions" ]]; then batch_args+=(--max-conditions "$max_conditions"); fi; \
      if [[ -n "$condition_id" ]]; then batch_args+=(--condition-id "$condition_id"); fi; \
      if [[ -n "$resume_batch" ]]; then batch_args+=(--resume-batch "$resume_batch"); fi; \
      if [[ -n "$capture_launch_env" ]]; then batch_args+=(--capture-launch-environment "$capture_launch_env"); fi; \
      {{HTML_PERFORMANCE_SCIPY_ENV}} python3 scripts/release/run_html_performance.py --bootstrap {{HTML_PERFORMANCE_REPLAY_ARGS}}produce --repo "{{REPO_ROOT}}" "${capacity_args[@]}" --catalog-plan "$manifest" ${batch_args[@]+"${batch_args[@]}"}

# 同一sourceの時間と保持メモリを再検証し、全84条件と現行memory policyを要求する。
html-performance-nonregression-check evidence_dir='':
    {{HTML_PERFORMANCE_SCIPY_ENV}} python3 scripts/release/run_html_performance.py --bootstrap {{HTML_PERFORMANCE_REPLAY_ARGS}}verify {{if evidence_dir == "" { "" } else { "--evidence-dir " + quote(evidence_dir) }}} --require-current-memory-policy

# 既存の操作証跡と容量保護から、描画比較で使う候補CLIのビルド証跡を作る。
html-native-frame-build-proof run_id:
    #!/usr/bin/env bash
    set -euo pipefail
    repo={{quote(REPO_ROOT)}}
    run_id={{quote(run_id)}}
    if [[ ! "$run_id" =~ ^[A-Za-z0-9][A-Za-z0-9._-]*$ ]]; then
      printf '%s\n' 'The frame proof requires a new run ID.' >&2
      exit 2
    fi
    if [[ "$(uname -s)" != Darwin || "$(uname -m)" != arm64 ]]; then
      printf '%s\n' 'The frame proof requires macOS Apple Silicon.' >&2
      exit 2
    fi
    just html-performance-owner-lock-check >&2
    just capacity-admission >&2
    stage="$repo/tmp/html-performance-stage90"
    mkdir -p "$stage"
    [[ ! -L "$stage" && "$(cd -- "$stage" && pwd -P)" == "$stage" ]]
    run="$stage/$run_id"
    mkdir -m 700 "$run"
    report="$run/interaction/krr.json"
    HTML_INTERACTION_REPORT="$report" HTML_INTERACTION_OUTPUT="$run/interaction/chrome" \
      just html-interaction-check >&2
    binding_directory="$run/capacity"
    binding_sha="$(python3 -B scripts/build/initialize_ci_capacity_state.py --root "$repo" \
      --interaction-report "$report" --binding-directory "$binding_directory" --catalog-root "$run")"
    {{HTML_PERFORMANCE_SCIPY_ENV}} python3 scripts/release/run_html_performance.py \
      --bootstrap {{HTML_PERFORMANCE_REPLAY_ARGS}}produce --repo "$repo" --candidate-build-only \
      --capacity-binding "$binding_directory/binding.json" --capacity-binding-sha256 "$binding_sha" \
      --output "$run/native-frame-proof"

# 同一SHAの完了した実測CIからimmutableな生計測証跡を取得する。
html-performance-evidence-acquire:
    {{HTML_PERFORMANCE_SCIPY_ENV}} python3 scripts/release/run_html_performance.py --bootstrap verify --acquire

# 元測定と現HEADのbuild proofを検証し、再利用要求を排他的に作る。
html-performance-evidence-reuse measured_dir measured_manifest_sha256 current_build_dir current_build_manifest_sha256 current_build_artifact_path current_build_artifact_sha256 request_output:
    {{HTML_PERFORMANCE_SCIPY_ENV}} python3 scripts/release/run_html_performance.py --bootstrap reuse --repo {{quote(REPO_ROOT)}} --measured-dir {{quote(measured_dir)}} --measured-manifest-sha256 {{quote(measured_manifest_sha256)}} --current-build-dir {{quote(current_build_dir)}} --current-build-manifest-sha256 {{quote(current_build_manifest_sha256)}} --current-build-artifact-path {{quote(current_build_artifact_path)}} --current-build-artifact-sha256 {{quote(current_build_artifact_sha256)}} --request-output {{quote(request_output)}} --require-current-memory-policy

html-performance-evidence-promote evidence_dir promotion_evidence_dir run_id reuse_request='':
    {{HTML_PERFORMANCE_SCIPY_ENV}} python3 scripts/release/run_html_performance.py --bootstrap promote --repo {{quote(REPO_ROOT)}} --evidence-dir {{quote(evidence_dir)}} --promotion-evidence-dir {{quote(promotion_evidence_dir)}} --run-id {{quote(run_id)}}{{if reuse_request == "" { "" } else { " --reuse-request " + quote(reuse_request) }}}

# coverageは性能producerと分離し、元のlocal lifecycleを維持する。
performance-harness-coverage:
    CARGO={{quote(CARGO)}} TEST_THREADS={{quote(TEST_THREADS)}} python3 scripts/hooks/run_locked_command.py --performance-coverage

[private]
performance-harness-coverage-run:
    mkdir -p "{{REPO_ROOT}}/tmp/quality/standalone-performance-coverage"
    python3 scripts/release/native_coverage_result_cli.py --repo "{{REPO_ROOT}}" local-begin --producer performance
    CARGO_TARGET_DIR="{{REPO_ROOT}}/target" CARGO_LLVM_COV_TARGET_DIR="{{REPO_ROOT}}/target/llvm-cov-performance-baseline" python3 scripts/build/cargo_capacity_guard.py --coverage-domain performance-baseline -- {{CARGO}} llvm-cov clean --manifest-path scripts/html/performance-harness/Cargo.toml --workspace --locked
    CARGO_TARGET_DIR="{{REPO_ROOT}}/target" CARGO_LLVM_COV_TARGET_DIR="{{REPO_ROOT}}/target/llvm-cov-performance-baseline" python3 scripts/build/cargo_capacity_guard.py --coverage-collection-domain performance-baseline -- {{CARGO}} llvm-cov --manifest-path scripts/html/performance-harness/Cargo.toml --workspace --all-targets --no-default-features --features baseline --locked --profile krr-coverage --ignore-filename-regex {{quote(COVERAGE_TEST_ONLY_IGNORE_FILENAME_REGEX)}} --json --output-path "{{REPO_ROOT}}/tmp/quality/standalone-performance-coverage/baseline.json"{{TEST_THREAD_ARGS}}
    CARGO_TARGET_DIR="{{REPO_ROOT}}/target" CARGO_LLVM_COV_TARGET_DIR="{{REPO_ROOT}}/target/llvm-cov-performance-candidate" python3 scripts/build/cargo_capacity_guard.py --coverage-domain performance-candidate -- {{CARGO}} llvm-cov clean --manifest-path scripts/html/performance-harness/Cargo.toml --workspace --locked
    CARGO_TARGET_DIR="{{REPO_ROOT}}/target" CARGO_LLVM_COV_TARGET_DIR="{{REPO_ROOT}}/target/llvm-cov-performance-candidate" python3 scripts/build/cargo_capacity_guard.py --coverage-collection-domain performance-candidate -- {{CARGO}} llvm-cov --manifest-path scripts/html/performance-harness/Cargo.toml --workspace --all-targets --no-default-features --features candidate --locked --profile krr-coverage --ignore-filename-regex {{quote(COVERAGE_TEST_ONLY_IGNORE_FILENAME_REGEX)}} --json --output-path "{{REPO_ROOT}}/tmp/quality/standalone-performance-coverage/candidate.json"{{TEST_THREAD_ARGS}}
    python3 scripts/release/native_coverage_result_cli.py --repo "{{REPO_ROOT}}" local-collect-finish --producer performance --producer-exit 0
    python3 scripts/release/native_coverage_result_cli.py --repo "{{REPO_ROOT}}" local-collection-validate --producer performance

performance-coverage-result-check:
    python3 scripts/release/native_coverage_local_aggregate.py --repo "{{REPO_ROOT}}" --producer performance

import 'scripts/html/fidelity.just'
