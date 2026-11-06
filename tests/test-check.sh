#!/bin/bash
# Check report retention, failure propagation and immutable-runtime behavior.
set -euo pipefail
repository=$(cd "$(dirname "$0")/.." && pwd)
work=$(mktemp -d "${TMPDIR:-/tmp}/zufe check tests.XXXXXX")
work=$(cd "$work" && pwd -P)
trap 'rm -rf "$work"' EXIT
fixture="$work/repository with spaces"
commands="$work/mock commands"
state="$work/state"
mkdir -p "$fixture/scripts" "$fixture/tests" "$commands" "$state" "$work/tmp" "$work/outside"
cp "$repository/scripts/check.sh" "$fixture/scripts/check.sh"
printf '#!/bin/bash\nexit 0\n' > "$fixture/tests/test-check.sh"
printf '' > "$fixture/tests/test-compose.py"
for name in test-anonymity.py test-abstract-spacing.py test-font-lock.py test-packaging.py test-runtime.py; do
    : > "$fixture/tests/$name"
done
: > "$fixture/scripts/verify.py"
cat > "$work/mock-tool" <<'MOCK'
#!/bin/bash
set -euo pipefail
name=${0##*/}
printf '%s %s\n' "$name" "$*" >> "$ZUFE_CHECK_TEST_STATE/calls"
[ "${TEXMFHOME:-}" = "$ZUFE_CHECK_TEST_ORIGINAL_TREE" ] || exit 95
if [ "${1:-}" = --version ]; then printf '%s mock version\n' "$name"; exit 0; fi
case "$name" in
    uname) printf 'Linux mock\n' ;;
    kpsewhich) printf '/opt/texlive/mock-resource\n' ;;
    dpkg-query)
        [ "$*" = -W ] || exit 94
        [ "${ZUFE_CHECK_TEST_FAILURE:-}" != inventory ] || exit 72
        printf 'texlive mock version\n' ;;
    python3|uv)
        printf '%s\n' "${ZUFE_FONT_DIR:-}" "${ZUFE_FONT_LOCK:-}" "${ZUFE_FONT_PYTHON:-}" > "$ZUFE_CHECK_TEST_STATE/font-environment"
        case "$*" in
            'export --offline --locked --script scripts/verify.py '*|*test-anonymity.py*|*test-abstract-spacing.py*|*test-font-lock.py*|*test_setup.py*|*test-packaging.py*|*test-runtime.py*|*test-compose.py*|*'scripts/verify.py --self-test') exit 0 ;;
            *scripts/verify.py*)
                render_dir=
                for argument in "$@"; do
                    if [ "${previous:-}" = --work-dir ]; then render_dir=$argument; fi
                    previous=$argument
                done
                [ -n "$render_dir" ] || exit 92
                printf '%s\n' "$render_dir" >> "$ZUFE_CHECK_TEST_STATE/temporary-projects"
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
                        printf 'mock starter PDF\n' > "$render_dir/lifecycle/new thesis/_output/index.pdf" ;;
                    *) printf 'extra-render\n' >> "$ZUFE_CHECK_TEST_STATE/calls" ;;
                esac ;;
            *) printf 'Unexpected command: %s %s\n' "$name" "$*" >&2; exit 94 ;;
        esac ;;
    *) printf 'Runtime mutation or unexpected command: %s %s\n' "$name" "$*" >&2; exit 94 ;;
esac
MOCK
chmod +x "$work/mock-tool"
for tool in uname uv python3 quarto xelatex biber kpsewhich pdffonts dpkg-query brew tlmgr sudo; do
    ln -s "$work/mock-tool" "$commands/$tool"
done
fail() { printf 'FAIL shared check: %s\n' "$*" >&2; exit 1; }
run_check() {
    local failure=$1 expected=$2 actual=0
    shift 2
    : > "$state/calls"
    : > "$state/temporary-projects"
    (
        cd "$work/outside"
        export PATH="$commands:$PATH" TMPDIR="$work/tmp"
        export TEXMFHOME="$work/existing TeX tree"
        export ZUFE_CHECK_TEST_ORIGINAL_TREE="$TEXMFHOME"
        export ZUFE_CHECK_TEST_STATE="$state" ZUFE_CHECK_TEST_FAILURE="$failure"
        bash "$fixture/scripts/check.sh" "$@"
    ) > "$state/output" 2>&1 || actual=$?
    if [ "$actual" != "$expected" ]; then cat "$state/output" >&2; fail "expected $expected, got $actual ($failure)"; fi
    ! grep -Eq '^(brew|tlmgr|sudo) ' "$state/calls" || fail 'runtime was mutated'
    while IFS= read -r project; do
        [ ! -e "$project" ] || fail "temporary project retained: $project"
    done < "$state/temporary-projects"
}
run_check '' 0
run_check '' 0
set -- "$fixture/.work/checks"/run.*/artifacts
[ "$#" = 2 ] || fail 'repeated runs shared a result directory'
for artifacts in "$@"; do
    [ -f "$artifacts/summary.txt" ] && [ -f "$artifacts/steps.tsv" ] || fail 'run reports missing'
    [ -f "$artifacts/starter.pdf" ] || fail 'starter PDF not retained'
done
grep -q '^extra-render$' "$state/calls" || fail 'extra regression did not run'
printf 'PASS shared check: independent runs preserve the preinstalled runtime\n'
run_check render 42
grep -q 'intentional render failure' "$state/output" || fail 'tee hid the render error'
! grep -q '^extra-render$' "$state/calls" || fail 'continued after failure'
grep -r -q 'failed PDF for inspection' "$fixture/.work/checks" || fail 'failed PDF lost'
grep -r -q 'failed TeX for inspection' "$fixture/.work/checks" || fail 'failed TeX lost'
printf 'PASS shared check: failure propagates and retains diagnostics before cleanup\n'
run_check inventory 72
grep -r -q '^inventory_exit_code=72$' "$fixture/.work/checks" || fail 'inventory failure lost'
printf 'PASS shared check: inventory failure cannot report success\n'
run_check '' 0 --contracts
! grep -Eq '^(default-render|extra-render)$' "$state/calls" || fail 'contracts rendered PDFs'
! grep -q 'tests/test-packaging.py --render$' "$state/calls" || fail 'contracts ran PDF checks'
grep -q 'Contract checks complete' "$state/output" || fail 'contract scope not reported'
printf 'PASS shared check: contract mode excludes font-dependent renders\n'
export ZUFE_FONT_DIR='relative fonts' ZUFE_FONT_LOCK='relative fonts.lock.json' ZUFE_FONT_PYTHON='runtime/python'
run_check '' 0 --contracts
[ "$(sed -n '1p' "$state/font-environment")" = "$work/outside/relative fonts" ] || fail 'font directory changed meaning'
[ "$(sed -n '2p' "$state/font-environment")" = "$work/outside/relative fonts.lock.json" ] || fail 'font lock changed meaning'
[ "$(sed -n '3p' "$state/font-environment")" = "$work/outside/runtime/python" ] || fail 'font Python changed meaning'
printf 'PASS shared check: caller-relative font paths survive project changes\n'
