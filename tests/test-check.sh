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
cat > "$work/mock-tool" <<'MOCK'
#!/bin/bash
set -euo pipefail
name=${0##*/}
printf '%s %s\n' "$name" "$*" >> "$ZUFE_CHECK_TEST_STATE/calls"
[ "${TYPST_FONT_PATHS:-}" = "$ZUFE_CHECK_TEST_ORIGINAL_FONTS" ] || exit 95
case "$name" in
    cp)
        if [ "${1:-}" != /opt/zufe/runtime.json ]; then exec /bin/cp "$@"; fi
        [ "${ZUFE_CHECK_TEST_FAILURE:-}" != environment ] || exit 72
        printf '{}\n' > "$2/runtime.json" ;;
    quarto)
        [ "$*" = 'pandoc lua tests/test-metadata.lua' ] || exit 94 ;;
    python3|uv)
        case "$*" in
            'export --offline --locked --script scripts/verify.py '*|*test-*.py*) exit 0 ;;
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
                    printf 'failed Typst for inspection\n' > "$render_dir/failed-case/papers/paper.typ"
                    printf 'intentional render failure\n' >&2
                    printf '{"status":"failed"}\n' > "$render_dir/artifacts/summary.json"
                    exit 42
                fi
                printf '{"status":"passed"}\n' > "$render_dir/artifacts/summary.json"
                printf 'mock PDF\n' > "$render_dir/artifacts/example.pdf"
                printf 'render-complete\n' >> "$ZUFE_CHECK_TEST_STATE/calls"
                mkdir -p "$render_dir/lifecycle/new thesis/_output"
                printf 'mock starter PDF\n' > "$render_dir/lifecycle/new thesis/_output/index.pdf" ;;
            *) printf 'Unexpected command: %s %s\n' "$name" "$*" >&2; exit 94 ;;
        esac ;;
    *) printf 'Runtime mutation or unexpected command: %s %s\n' "$name" "$*" >&2; exit 94 ;;
esac
MOCK
chmod +x "$work/mock-tool"
for tool in cp uv quarto python3 brew tlmgr sudo; do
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
        export TYPST_FONT_PATHS="$work/existing font directory"
        export ZUFE_CHECK_TEST_ORIGINAL_FONTS="$TYPST_FONT_PATHS"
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
    [ -f "$artifacts/environment/runtime.json" ] || fail 'runtime record not retained'
done
[ "$(grep -c '^render-complete$' "$state/calls")" = 1 ] || fail 'full regression did not run exactly once'
grep -q 'tests/test-review-forms.py -v$' "$state/calls" || fail 'review form renders missing'
grep -q 'tests/test-preview.py$' "$state/calls" || fail 'live preview checks missing'
grep -q 'tests/test-pdf-writing.py -v$' "$state/calls" || fail 'PDF writing checks missing'
grep -q 'tests/test-writing-stress.py$' "$state/calls" || fail 'long manuscript checks missing'
grep -q '^quarto pandoc lua tests/test-metadata.lua$' "$state/calls" || fail 'missing writing checks'
printf 'PASS shared check: independent runs preserve the preinstalled runtime\n'
run_check render 42
grep -q 'intentional render failure' "$state/output" || fail 'tee hid the render error'
! grep -q '^render-complete$' "$state/calls" || fail 'continued after failure'
grep -r -q 'failed PDF for inspection' "$fixture/.work/checks" || fail 'failed PDF lost'
grep -r -q 'failed Typst for inspection' "$fixture/.work/checks" || fail 'failed Typst lost'
printf 'PASS shared check: failure propagates and retains diagnostics before cleanup\n'
run_check environment 72
! grep -q '^python3 ' "$state/calls" || fail 'continued without runtime records'
printf 'PASS shared check: runtime record failure cannot report success\n'
run_check '' 0 --contracts
! grep -q '^render-complete$' "$state/calls" || fail 'contracts rendered PDFs'
! grep -q 'tests/test-packaging.py --render$' "$state/calls" || fail 'contracts ran PDF checks'
! grep -q 'tests/test-preview.py' "$state/calls" || fail 'contracts started the preview'
! grep -q 'tests/test-pdf-writing.py' "$state/calls" || fail 'contracts ran PDF writing checks'
! grep -q 'tests/test-writing-stress.py' "$state/calls" || fail 'contracts ran long PDF renders'
! grep -q 'tests/test-review-forms.py' "$state/calls" || fail 'contracts rendered review forms'
grep -q 'Contract checks complete' "$state/output" || fail 'contract scope not reported'
printf 'PASS shared check: contract mode excludes font-dependent renders\n'
