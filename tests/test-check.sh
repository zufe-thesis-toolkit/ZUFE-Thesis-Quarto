#!/bin/bash
# Exercise the shared check entry point without using real TeX or the network.
set -euo pipefail

repository=$(cd "$(dirname "$0")/.." && pwd)
work=$(mktemp -d "${TMPDIR:-/tmp}/zufe check tests.XXXXXX")
work=$(cd "$work" && pwd -P)
trap 'rm -rf "$work"' EXIT
fixture="$work/repository with spaces"
commands="$work/mock commands"
state="$work/state"
mkdir -p "$fixture/scripts" "$fixture/tests" "$fixture/_extensions/zufe-thesis" \
    "$commands" "$state" "$work/tmp" "$work/original user tree" "$work/outside"
cp "$repository/scripts/check.sh" "$fixture/scripts/check.sh"
printf 'keep original user packages\n' > "$work/original user tree/sentinel"

# These tests are stubs inside the fixture so the shared entry point cannot recurse.
for test in test-install-tex.sh test-check.sh; do
    printf '#!/bin/bash\nprintf "mock source checks passed\\n"\n' > "$fixture/tests/$test"
done
: > "$fixture/tests/test-anonymity.py"
: > "$fixture/tests/test-abstract-spacing.py"
: > "$fixture/tests/test-font-lock.py"
: > "$fixture/tests/test-packaging.py"
: > "$fixture/scripts/verify.py"

cat > "$fixture/_extensions/zufe-thesis/install-tex.sh" <<'INSTALLER'
#!/bin/bash
set -euo pipefail
case "$TEXMFHOME/" in "$ZUFE_CHECK_TEST_SANDBOX/"*) ;; *) exit 95 ;; esac
[ "$TEXMFHOME" != "$ZUFE_CHECK_TEST_ORIGINAL_TREE" ] || exit 96
[ -d "$TEXMFHOME" ] && [ -d "$TEXMFVAR" ] && [ -d "$TEXMFCONFIG" ] || exit 97
printf '%s\n' "$TEXMFHOME" "$TEXMFVAR" "$TEXMFCONFIG" >> "$ZUFE_CHECK_TEST_STATE/temporary-trees"
printf 'installer %s\n' "$*" >> "$ZUFE_CHECK_TEST_STATE/calls"
if [ "${ZUFE_CHECK_TEST_FAILURE:-}" = install ] && [ "$#" = 0 ]; then
    mkdir -p "$TMPDIR/zufe-tex-check.mock"
    printf 'failed TeX probe detail\n' > "$TMPDIR/zufe-tex-check.mock/check.log"
    printf 'failed Biber probe detail\n' > "$TMPDIR/zufe-tex-check.mock/probe.blg"
    printf 'intentional installer failure\n' >&2
    exit 41
fi
mkdir -p "$TEXMFHOME/tlpkg"
: > "$TEXMFHOME/tlpkg/texlive.tlpdb"
printf 'mock installer passed\n'
INSTALLER

cat > "$work/mock-tool" <<'MOCK'
#!/bin/bash
set -euo pipefail
name=${0##*/}
printf '%s %s\n' "$name" "$*" >> "$ZUFE_CHECK_TEST_STATE/calls"
if [ "${1:-}" = --version ]; then
    case "$name" in
        uv) printf 'uv 0.12.5\n' ;;
        quarto) printf '1.10.18\n' ;;
        *) printf '%s mock version\n' "$name" ;;
    esac
    exit 0
fi
case "$name" in
    uname) printf 'Darwin\n' ;;
    sw_vers) printf 'ProductName: macOS mock\n' ;;
    brew)
        [ "$*" = '--prefix biber' ] || exit 94
        printf '%s\n' "$ZUFE_CHECK_TEST_BREW_PREFIX"
        ;;
    kpsewhich)
        case "$*" in
            -var-value=TEXMFROOT) printf '%s/system\n' "$ZUFE_CHECK_TEST_SANDBOX" ;;
            -var-value=TEXMFHOME) printf '%s\n' "$TEXMFHOME" ;;
            -var-value=TEXMFVAR) printf '%s\n' "$TEXMFVAR" ;;
            -var-value=TEXMFCONFIG) printf '%s\n' "$TEXMFCONFIG" ;;
            '-engine=xetex -format=fmt xelatex.fmt') printf '%s/xelatex.fmt\n' "$TEXMFVAR" ;;
            *) exit 94 ;;
        esac
        ;;
    tlmgr)
        if [ "${1:-}" = --usermode ]; then
            [ "${2:-}" = --usertree ] && [ "${3:-}" = "$TEXMFHOME" ] || exit 93
            shift 3
        fi
        case "$*" in
            'info --only-installed')
                case "${ZUFE_CHECK_TEST_FAILURE:-}" in install|inventory) exit 72 ;; esac
                printf 'mock installed package\n'
                ;;
            *) exit 94 ;;
        esac
        ;;
    uv)
        printf '%s\n' "${ZUFE_FONT_DIR:-}" "${ZUFE_FONT_LOCK:-}" "${ZUFE_FONT_PYTHON:-}" > "$ZUFE_CHECK_TEST_STATE/font-environment"
        case "$*" in
            'lock --check --script scripts/verify.py') exit 0 ;;
            *test-anonymity.py*) printf 'mock anonymity passed\n'; exit 0 ;;
            *test-abstract-spacing.py*) printf 'mock abstract spacing passed\n'; exit 0 ;;
            *test-font-lock.py*) printf 'mock font lock checks passed\n'; exit 0 ;;
            *test-packaging.py*) printf 'mock packaging checks passed\n'; exit 0 ;;
            *'scripts/verify.py --self-test') printf 'mock verifier checks passed\n'; exit 0 ;;
            *'python --version') printf 'Python 3.12.13\n'; exit 0 ;;
            *scripts/verify.py*)
                render_dir=
                for argument in "$@"; do
                    if [ "${previous:-}" = --work-dir ]; then render_dir=$argument; fi
                    previous=$argument
                done
                [ -n "$render_dir" ] || exit 92
                mkdir -p "$render_dir/artifacts"
                if [ "${ZUFE_CHECK_TEST_FAILURE:-}" = render ]; then
                    mkdir -p "$render_dir/failed-case/papers"
                    printf 'failed PDF for inspection\n' > "$render_dir/failed-case/papers/paper.pdf"
                    printf 'failed TeX for inspection\n' > "$render_dir/failed-case/papers/paper.tex"
                    printf 'intentional render failure\n' >&2
                    printf '{"status":"failed"}\n' > "$render_dir/artifacts/summary.json"
                    exit 42
                fi
                printf '{"status":"passed"}\n' > "$render_dir/artifacts/summary.json"
                printf 'mock PDF\n' > "$render_dir/artifacts/example.pdf"
                case "$*" in
                    *--skip-extra*)
                        printf 'default-render\n' >> "$ZUFE_CHECK_TEST_STATE/calls"
                        mkdir -p "$render_dir/lifecycle/new thesis/_output"
                        printf 'mock starter PDF\n' > "$render_dir/lifecycle/new thesis/_output/index.pdf"
                        ;;
                    *) printf 'extra-render\n' >> "$ZUFE_CHECK_TEST_STATE/calls" ;;
                esac
                ;;
            *) printf 'Unexpected uv command: %s\n' "$*" >&2; exit 94 ;;
        esac
        ;;
    *) printf 'Unexpected command: %s %s\n' "$name" "$*" >&2; exit 94 ;;
esac
MOCK
chmod +x "$work/mock-tool"
for tool in uname sw_vers brew uv quarto xelatex biber tlmgr kpsewhich; do
    ln -s "$work/mock-tool" "$commands/$tool"
done

fail() { printf 'FAIL shared check: %s\n' "$*" >&2; exit 1; }
run_check() {
    local failure=$1 expected=$2 actual=0
    shift 2
    : > "$state/calls"
    : > "$state/temporary-trees"
    (
        cd "$work/outside"
        export PATH="$commands:$PATH" TMPDIR="$work/tmp"
        export TEXMFHOME="$work/original user tree"
        export TEXMFVAR="$TEXMFHOME" TEXMFCONFIG="$TEXMFHOME"
        export ZUFE_CHECK_TEST_SANDBOX="$work" ZUFE_CHECK_TEST_STATE="$state"
        export ZUFE_CHECK_TEST_ORIGINAL_TREE="$TEXMFHOME" ZUFE_CHECK_TEST_FAILURE="$failure"
        export ZUFE_CHECK_TEST_BREW_PREFIX="$work"
        bash "$fixture/scripts/check.sh" "$@"
    ) > "$state/output" 2>&1 || actual=$?
    if [ "$actual" != "$expected" ]; then
        cat "$state/output" >&2
        fail "expected exit $expected, got $actual ($failure)"
    fi
    [ "$(cat "$work/original user tree/sentinel")" = 'keep original user packages' ] || fail 'original tree changed'
    if [ "${1:-}" = --contracts ]; then
        [ ! -s "$state/temporary-trees" ] || fail 'contract checks entered real TeX setup'
        ! grep -q '^installer ' "$state/calls" || fail 'contract checks ran the installer'
    else
        [ -s "$state/temporary-trees" ] || fail 'installer did not receive isolated directories'
    fi
    while IFS= read -r tree; do
        [ ! -e "$tree" ] || fail "temporary tree retained: $tree"
    done < "$state/temporary-trees"
}

run_check '' 0
grep -q '^extra-render$' "$state/calls" || fail 'extra regression did not run'
grep -q 'tests/test-packaging.py --render$' "$state/calls" || fail 'local packaging PDF and preview checks did not run'
run_check '' 0
set -- "$fixture/.work/checks"/run.*/artifacts
[ "$#" = 2 ] || fail 'repeated runs did not use independent result directories'
for artifacts in "$@"; do
    [ -f "$artifacts/summary.txt" ] || fail 'missing run summary'
    [ -f "$artifacts/steps.tsv" ] || fail 'missing step timings'
    find "$artifacts" -name '*.pdf' -print | grep -q . || fail 'PDF artifacts were not retained'
done
printf 'PASS shared check: isolated success and repeat runs\n'

run_check install 41
grep -q 'intentional installer failure' "$state/output" || fail 'installer error was hidden by tee'
! grep -q 'test-anonymity.py' "$state/calls" || fail 'continued after installer failure'
grep -r -q 'intentional installer failure' "$fixture/.work/checks" || fail 'installer failure log missing'
grep -r -q 'failed TeX probe detail' "$fixture/.work/checks" || fail 'TeX probe log was lost during cleanup'
grep -r -q 'failed Biber probe detail' "$fixture/.work/checks" || fail 'Biber probe log was lost during cleanup'
printf 'PASS shared check: installer failure and diagnostic errors preserve exit status\n'

run_check render 42
grep -q 'intentional render failure' "$state/output" || fail 'render error was hidden by tee'
! grep -q '^extra-render$' "$state/calls" || fail 'continued after rendering failure'
grep -r -q 'intentional render failure' "$fixture/.work/checks" || fail 'render failure log missing'
grep -r -q 'failed PDF for inspection' "$fixture/.work/checks" || fail 'failed PDF was lost during cleanup'
grep -r -q 'failed TeX for inspection' "$fixture/.work/checks" || fail 'failed TeX was lost during cleanup'
printf 'PASS shared check: render failure keeps logs and cleans temporary trees\n'

run_check inventory 72
grep -q '^extra-render$' "$state/calls" || fail 'inventory test did not complete the regression'
grep -r -q '^inventory_exit_code=72$' "$fixture/.work/checks" || fail 'inventory failure was not recorded'
printf 'PASS shared check: inventory failure cannot report a successful run\n'

run_check '' 0 --contracts
! grep -q '^default-render$\|^extra-render$' "$state/calls" || fail 'contract checks rendered a PDF'
! grep -q 'tests/test-packaging.py --render$' "$state/calls" || fail 'contract checks started PDF or preview tests'
grep -q 'Contract checks complete' "$state/output" || fail 'contract-only scope was not reported'
printf 'PASS shared check: hosted contract mode does not install TeX or render PDFs\n'

export ZUFE_FONT_DIR='relative fonts' ZUFE_FONT_LOCK='relative fonts.lock.json' ZUFE_FONT_PYTHON='runtime/python'
run_check '' 0 --contracts
[ "$(sed -n '1p' "$state/font-environment")" = "$work/outside/relative fonts" ] || fail 'font directory lost caller-relative meaning'
[ "$(sed -n '2p' "$state/font-environment")" = "$work/outside/relative fonts.lock.json" ] || fail 'font lock lost caller-relative meaning'
[ "$(sed -n '3p' "$state/font-environment")" = "$work/outside/runtime/python" ] || fail 'font Python lost caller-relative meaning'
printf 'PASS shared check: explicit font paths are resolved before entering temporary projects\n'
