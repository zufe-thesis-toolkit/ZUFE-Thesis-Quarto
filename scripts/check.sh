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
for variable in ZUFE_FONT_DIR ZUFE_FONT_LOCK ZUFE_FONT_PYTHON; do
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
export ZUFE_FONT_DIR="${ZUFE_FONT_DIR:-$PWD/_extensions/zufe-thesis/zufe-quarto-assets/fonts}"
export ZUFE_TEX_BUNDLE="${ZUFE_TEX_BUNDLE:-preinstalled TeX runtime}"

run_step() {
    local name=$1 step_started=$SECONDS status=0
    shift
    printf '\n== %s ==\n' "$name"
    "$@" 2>&1 | tee "$artifacts/logs/$name.log" || status=$?
    printf '%s\t%s\t%s\n' "$name" "$status" "$((SECONDS - step_started))" >> "$artifacts/steps.tsv"
    return "$status"
}

record_environment() {
    local status=0 variable value
    {
        uname -a || status=$?
        command -v quarto uv python3 xelatex biber kpsewhich || status=$?
        quarto --version || status=$?
        uv --version || status=$?
        python3 --version || status=$?
        xelatex --version || status=$?
        biber --version || status=$?
        for variable in TEXMFROOT TEXMFHOME TEXMFVAR TEXMFCONFIG; do
            value=$(kpsewhich -var-value="$variable") || status=$?
            printf '%s=%s\n' "$variable" "$value"
        done
        kpsewhich -engine=xetex -format=fmt xelatex.fmt || status=$?
    } > "$artifacts/environment/tools.txt" 2>&1 || status=$?
    if command -v dpkg-query >/dev/null; then
        dpkg-query -W > "$artifacts/environment/packages.txt" 2>&1 || status=$?
    fi
    return "$status"
}

collect_results() {
    local failed_status=$1 suite log relative target
    local diagnostic_names=(-name '*.log' -o -name '*.blg')
    if [ "$failed_status" -ne 0 ]; then
        diagnostic_names+=(-o -name 'paper.pdf' -o -name 'paper.tex' -o -name 'index.pdf' -o -name 'index.tex')
    fi
    for suite in default extra; do
        if [ -d "$scratch/$suite/artifacts" ]; then
            cp -R "$scratch/$suite/artifacts" "$artifacts/$suite" || return
        fi
        if [ -d "$scratch/$suite" ]; then
            while IFS= read -r -d '' log; do
                relative=${log#"$scratch/$suite/"}
                target="$artifacts/diagnostics/$suite/$relative"
                mkdir -p "$(dirname "$target")" || return
                cp "$log" "$target" || return
            done < <(find "$scratch/$suite" -type f \( "${diagnostic_names[@]}" \) -print0)
        fi
    done
    if [ -f "$scratch/default/lifecycle/new thesis/_output/index.pdf" ]; then
        cp "$scratch/default/lifecycle/new thesis/_output/index.pdf" "$artifacts/starter.pdf" || return
    fi
}

finish() {
    local status=$? inventory_status=0 collection_status=0 cleanup_status=0
    trap - EXIT
    set +e
    if [ -n "$scratch" ]; then
        record_environment > "$artifacts/environment/inventory.log" 2>&1 || inventory_status=$?
        collect_results "$status" || collection_status=$?
        rm -rf -- "$scratch" || cleanup_status=$?
        if [ "$status" -eq 0 ]; then
            if [ "$inventory_status" -ne 0 ]; then status=$inventory_status;
            elif [ "$collection_status" -ne 0 ]; then status=$collection_status;
            elif [ "$cleanup_status" -ne 0 ]; then status=$cleanup_status; fi
        fi
    fi
    {
        printf 'exit_code=%s\nelapsed_seconds=%s\n' "$status" "$((SECONDS - started))"
        printf 'inventory_exit_code=%s\n' "$inventory_status"
        printf 'collection_exit_code=%s\ncleanup_exit_code=%s\n' "$collection_status" "$cleanup_status"
    } > "$artifacts/summary.txt"
    if [ "$status" -eq 0 ]; then printf '\nPASS'; else printf '\nFAIL (exit %s)' "$status"; fi
    printf ': %s seconds. Reports: %s\n' "$((SECONDS - started))" "$artifacts"
    exit "$status"
}
trap finish EXIT
trap 'exit 130' INT
trap 'exit 143' TERM

check_tools() {
    local tool
    local required=(quarto uv python3 git)
    if [ "$contracts_only" = false ]; then required+=(xelatex biber kpsewhich pdffonts); fi
    for tool in "${required[@]}"; do
        command -v "$tool" >/dev/null || { printf 'Missing prerequisite in runtime: %s\n' "$tool" >&2; return 1; }
    done
}

check_script_lock() {
    uv export --offline --locked --script scripts/verify.py --format requirements.txt \
        --output-file "$artifacts/environment/verification-requirements.txt" >/dev/null
}

run_step prerequisites check_tools
run_step check-mocks bash tests/test-check.sh
run_step docker-compose python3 tests/test-compose.py
run_step runtime python3 tests/test-runtime.py
run_step font-lock python3 tests/test-font-lock.py
run_step font-setup python3 .docker/fonts/test_setup.py
run_step script-lock check_script_lock
run_step verifier-mocks python3 scripts/verify.py --self-test
run_step packaging python3 tests/test-packaging.py
if [ "$contracts_only" = true ]; then
    printf 'Contract checks complete; PDF rendering requires a separate full run with private fonts.\n'
    exit 0
fi

scratch=$(mktemp -d "${TMPDIR:-/tmp}/zufe-check.XXXXXX")
run_step packaging-pdf python3 tests/test-packaging.py --render
run_step anonymity python3 tests/test-anonymity.py --require-tex
run_step abstract-spacing python3 tests/test-abstract-spacing.py --work-dir "$artifacts/abstract-spacing"
run_step default python3 scripts/verify.py --skip-extra --work-dir "$scratch/default"
run_step extra python3 scripts/verify.py --skip-matrix --skip-lifecycle --work-dir "$scratch/extra"
