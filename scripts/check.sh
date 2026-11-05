#!/bin/bash
# Shared contract checks for GitHub; full macOS PDF acceptance runs locally.
set -euo pipefail

contracts_only=false
case "${1:-}" in
    -h|--help)
        printf '%s\n' 'Usage: bash scripts/check.sh [--contracts]' \
            'Full PDF checks require macOS, Quarto 1.10.18, uv 0.12.5, BasicTeX, Homebrew Biber and thesis fonts.' \
            '--contracts runs packaging and failure-path tests without TeX or private fonts.' \
            'Installs test packages in temporary TeX directories; keeps reports in .work/checks/.'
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
# 各测试保存自己的报告，不改写作者环境指定的报告。
unset ZUFE_FONT_REPORT
cd "$repository"
mkdir -p .work/checks
run_dir=$(mktemp -d "$repository/.work/checks/run.XXXXXX")
artifacts="$run_dir/artifacts"
mkdir -p "$artifacts/logs" "$artifacts/environment"
printf 'step\texit_code\tseconds\n' > "$artifacts/steps.tsv"
started=$SECONDS
scratch=
export UV_PYTHON_PREFERENCE=only-managed UV_PYTHON=3.12.13 PYTHONIOENCODING=utf-8
export ZUFE_FONT_DIR="${ZUFE_FONT_DIR:-$PWD/_extensions/zufe-thesis/zufe-quarto-assets/fonts}"
export ZUFE_TEX_BUNDLE='BasicTeX + Homebrew Biber + isolated user TEXMF'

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
        sw_vers || status=$?
        command -v quarto uv xelatex biber tlmgr || status=$?
        quarto --version || status=$?
        uv --version || status=$?
        xelatex --version || status=$?
        biber --version || status=$?
        for variable in TEXMFROOT TEXMFHOME TEXMFVAR TEXMFCONFIG; do
            value=$(kpsewhich -var-value="$variable") || status=$?
            printf '%s=%s\n' "$variable" "$value"
        done
        kpsewhich -engine=xetex -format=fmt xelatex.fmt || status=$?
    } > "$artifacts/environment/tools.txt" 2>&1 || status=$?
    tlmgr info --only-installed > "$artifacts/environment/system-packages.txt" 2>&1 || status=$?
    if [ -f "$TEXMFHOME/tlpkg/texlive.tlpdb" ]; then
        tlmgr --usermode --usertree "$TEXMFHOME" info --only-installed \
            > "$artifacts/environment/user-packages.txt" 2>&1 || status=$?
    fi
    return "$status"
}

collect_results() {
    local failed_status=$1 suite log relative target probe
    local diagnostic_names=(-name '*.log' -o -name '*.blg')
    if [ "$failed_status" -ne 0 ]; then
        diagnostic_names+=(-o -name 'paper.pdf' -o -name 'paper.tex' -o -name 'index.pdf' -o -name 'index.tex')
    fi
    for suite in default extra; do
        if [ -d "$scratch/$suite/artifacts" ]; then
            cp -R "$scratch/$suite/artifacts" "$artifacts/$suite" || return
        fi
        # Preserve fixture logs even if the Python runner fails before its report.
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
    for probe in "$scratch/tmp"/zufe-tex-check.*; do
        [ -d "$probe" ] || continue
        mkdir -p "$artifacts/diagnostics/install-tex" || return
        cp -R "$probe" "$artifacts/diagnostics/install-tex/" || return
    done
}

finish() {
    local status=$? inventory_status=0 collection_status=0 cleanup_status=0
    trap - EXIT
    set +e
    if [ -n "$scratch" ]; then
        # Diagnostic errors must not hide the original test failure.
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
    local tool quarto_version uv_version
    local required=(quarto uv)
    if [ "$contracts_only" = false ]; then
        [ "$(uname -s)" = Darwin ] || { printf 'Full PDF checks require macOS.\n' >&2; return 1; }
        required+=(brew xelatex biber tlmgr kpsewhich)
    fi
    for tool in "${required[@]}"; do
        command -v "$tool" >/dev/null || { printf 'Missing prerequisite: %s\n' "$tool" >&2; return 1; }
    done
    quarto_version=$(quarto --version)
    [ "$quarto_version" = 1.10.18 ] || { printf 'Quarto 1.10.18 required; found %s.\n' "$quarto_version" >&2; return 1; }
    uv_version=$(uv --version)
    case "$uv_version" in
        'uv 0.12.5'|'uv 0.12.5 '*) ;;
        *) printf 'uv 0.12.5 required; found %s.\n' "$uv_version" >&2; return 1 ;;
    esac
}

run_step prerequisites check_tools
run_step installer-mocks bash tests/test-install-tex.sh
run_step check-mocks bash tests/test-check.sh
run_step font-lock uv run --no-project --python "$UV_PYTHON" tests/test-font-lock.py
run_step script-lock uv lock --check --script scripts/verify.py
run_step verifier-mocks uv run --locked --script scripts/verify.py --self-test
run_step packaging uv run --no-project --python "$UV_PYTHON" tests/test-packaging.py
if [ "$contracts_only" = true ]; then
    printf 'Contract checks complete; PDF rendering is required separately with bash scripts/check.sh.\n'
    exit 0
fi

scratch=$(mktemp -d "${TMPDIR:-/tmp}/zufe-check.XXXXXX")
export TEXMFHOME="$scratch/texmf" TEXMFVAR="$scratch/var" TEXMFCONFIG="$scratch/config"
mkdir "$TEXMFHOME" "$TEXMFVAR" "$TEXMFCONFIG"
# Also contain failure probes created by install-tex.sh.
mkdir "$scratch/tmp"
export TMPDIR="$scratch/tmp"
run_step install-tex bash _extensions/zufe-thesis/install-tex.sh
run_step check-tex bash _extensions/zufe-thesis/install-tex.sh --check
run_step packaging-pdf uv run --no-project --python "$UV_PYTHON" tests/test-packaging.py --render
run_step anonymity uv run --no-project --python "$UV_PYTHON" tests/test-anonymity.py --require-tex
run_step abstract-spacing uv run --no-project --python "$UV_PYTHON" tests/test-abstract-spacing.py --work-dir "$artifacts/abstract-spacing"
run_step default uv run --locked --script scripts/verify.py --skip-extra --work-dir "$scratch/default"
run_step extra uv run --locked --script scripts/verify.py --skip-matrix --skip-lifecycle --work-dir "$scratch/extra"
