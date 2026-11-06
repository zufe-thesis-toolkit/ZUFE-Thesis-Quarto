#!/bin/bash
# Run inside the Quarto image; the runtime is already installed and immutable.
set -euo pipefail

contracts_only=false
case "${1:-}" in
    -h|--help)
        printf '%s\n' 'Usage: bash scripts/check.sh [--contracts]' \
            'Runs against the preinstalled Quarto, Python and TeX environment.' \
            '--contracts checks packaging and failure paths without private fonts or PDF rendering.' \
            'Full acceptance uses ZUFE_FONT_DIR and retains reports in .work/checks/.'
        exit 0 ;;
    --contracts) [ "$#" -eq 1 ] || exit 2; contracts_only=true ;;
    '') [ "$#" -eq 0 ] || exit 2 ;;
    *) printf 'Unknown argument: %s\n' "$1" >&2; exit 2 ;;
esac

caller_directory=$PWD
repository=$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd -P)
# 子测试会切换到临时工程，先固定用户环境路径在调用位置的含义。
for variable in ZUFE_FONT_DIR ZUFE_FONT_PYTHON; do
    value=${!variable-}
    [ -n "$value" ] || continue
    if [ "$variable" = ZUFE_FONT_PYTHON ] && [[ $value != */* ]]; then continue; fi
    case "$value" in /*) ;; *) export "$variable=$caller_directory/$value" ;; esac
done
unset ZUFE_FONT_REPORT
cd "$repository"
mkdir -p .work/checks
run_dir=$(mktemp -d "$repository/.work/checks/run.XXXXXX")
artifacts="$run_dir/artifacts"
mkdir -p "$artifacts/logs" "$artifacts/environment"
printf 'step\texit_code\tseconds\n' > "$artifacts/steps.tsv"
started=$SECONDS
scratch=
export UV_PYTHON_PREFERENCE=only-system UV_PYTHON_DOWNLOADS=never PYTHONIOENCODING=utf-8
export ZUFE_FONT_DIR="${ZUFE_FONT_DIR:-/fonts}"
export ZUFE_TEX_BUNDLE="${ZUFE_TEX_BUNDLE:-preinstalled TeX runtime}"

run_step() {
    local name=$1 step_started=$SECONDS status=0
    shift
    printf '\n== %s ==\n' "$name"
    "$@" 2>&1 | tee "$artifacts/logs/$name.log" || status=$?
    printf '%s\t%s\t%s\n' "$name" "$status" "$((SECONDS - step_started))" >> "$artifacts/steps.tsv"
    return "$status"
}

collect_results() {
    local failed_status=$1 log relative target
    local diagnostic_names=(-name '*.log' -o -name '*.blg')
    if [ "$failed_status" -ne 0 ]; then
        diagnostic_names+=(-o -name 'paper.pdf' -o -name 'paper.tex' -o -name 'index.pdf' -o -name 'index.tex')
    fi
    if [ -d "$scratch/verify/artifacts" ]; then
        cp -R "$scratch/verify/artifacts" "$artifacts/verify" || return
    fi
    while IFS= read -r -d '' log; do
        relative=${log#"$scratch/"}
        target="$artifacts/diagnostics/$relative"
        mkdir -p "$(dirname "$target")" || return
        cp "$log" "$target" || return
    done < <(find "$scratch" -type f \( "${diagnostic_names[@]}" \) -print0)
    if [ -f "$scratch/verify/lifecycle/new thesis/_output/index.pdf" ]; then
        cp "$scratch/verify/lifecycle/new thesis/_output/index.pdf" "$artifacts/starter.pdf" || return
    fi
}

finish() {
    local status=$? collection_status=0 cleanup_status=0
    trap - EXIT
    set +e
    if [ -n "$scratch" ]; then
        collect_results "$status" || collection_status=$?
        rm -rf -- "$scratch" || cleanup_status=$?
        if [ "$status" -eq 0 ]; then
            if [ "$collection_status" -ne 0 ]; then status=$collection_status;
            elif [ "$cleanup_status" -ne 0 ]; then status=$cleanup_status; fi
        fi
    fi
    {
        printf 'exit_code=%s\nelapsed_seconds=%s\n' "$status" "$((SECONDS - started))"
        printf 'collection_exit_code=%s\ncleanup_exit_code=%s\n' "$collection_status" "$cleanup_status"
    } > "$artifacts/summary.txt"
    if [ "$status" -eq 0 ]; then printf '\nPASS'; else printf '\nFAIL (exit %s)' "$status"; fi
    printf ': %s seconds. Reports: %s\n' "$((SECONDS - started))" "$artifacts"
    exit "$status"
}
trap finish EXIT
trap 'exit 130' INT
trap 'exit 143' TERM

check_script_lock() {
    uv export --offline --locked --script scripts/verify.py --format requirements.txt \
        --output-file "$artifacts/environment/verification-requirements.txt" >/dev/null
}

# 镜像清单已包含工具版本和依赖摘要，runtime 测试负责核对实物。
run_step environment cp /opt/zufe/tex-build.json /opt/zufe/quarto-build.json "$artifacts/environment/"
run_step check-mocks bash tests/test-check.sh
run_step runtime python3 tests/test-runtime.py
run_step fonts python3 tests/test-fonts.py
run_step font-setup python3 .docker/fonts/test_setup.py
run_step script-lock check_script_lock
run_step verifier-mocks python3 tests/test-verify.py
if [ "$contracts_only" = true ]; then
    run_step packaging python3 tests/test-packaging.py
    printf 'Contract checks complete; PDF rendering requires a separate full run with private fonts.\n'
    exit 0
fi

scratch=$(mktemp -d "${TMPDIR:-/tmp}/zufe-check.XXXXXX")
run_step packaging-pdf python3 tests/test-packaging.py --render
run_step anonymity python3 tests/test-anonymity.py
run_step abstract-spacing python3 tests/test-abstract-spacing.py --work-dir "$artifacts/abstract-spacing"
run_step render python3 scripts/verify.py --work-dir "$scratch/verify"
