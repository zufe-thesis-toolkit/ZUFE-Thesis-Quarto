#!/bin/bash
# Exercise installer behavior without contacting TeX Live or changing real packages.
set -eu

repository=$(cd "$(dirname "$0")/.." && pwd)
work=$(mktemp -d "${TMPDIR:-/tmp}/zufe installer tests.XXXXXX")
trap 'rm -rf "$work"' EXIT
installer="$work/extension with spaces/install-tex.sh"
bin="$work/TeX binaries"
poison="$work/unselected binaries"
export ZUFE_TEST_STATE="$work/state"
mkdir -p "$(dirname "$installer")" "$bin" "$poison" "$ZUFE_TEST_STATE"
: > "$ZUFE_TEST_STATE/xelatex.fmt"
cp "$repository/_extensions/zufe-thesis/install-tex.sh" "$installer"
printf '# Small fixture dependency set\nalpha\nbiber\n\ngamma\nxetex\n' > "$(dirname "$installer")/tex-packages.txt"

cat > "$work/mock-tool" <<'MOCK'
#!/bin/bash
set -eu
tool=${0##*/}
printf '%s %s\n' "$tool" "$*" >> "$ZUFE_TEST_STATE/calls"
if [ "${1:-}" = --version ]; then
    [ "$tool" != biber ] || [ "${ZUFE_TEST_BIBER_FAIL:-0}" = 0 ] || exit 41
    printf '%s mock version\n' "$tool"
    exit 0
fi
case "$tool" in
    tlmgr)
        case "${1:-}" in
            info)
                [ "$*" = 'info --only-installed --data name' ] || exit 93
                [ "${ZUFE_TEST_QUERY_FAIL:-0}" = 0 ] || exit 42
                cat "$ZUFE_TEST_STATE/installed"
                ;;
            install)
                shift
                printf '%s\n' "$*" >> "$ZUFE_TEST_STATE/mutations"
                [ "${ZUFE_TEST_INSTALL_FAIL:-0}" = 0 ] || exit 43
                printf '%s\n' "$@" >> "$ZUFE_TEST_STATE/installed"
                for package in "$@"; do
                    if [ "$package" = biber ] && [ ! -x "${0%/*}/biber" ]; then
                        cp "$0" "${0%/*}/biber"
                    fi
                    if [ "$package" = xetex ] && [ ! -x "${0%/*}/xelatex" ]; then
                        cp "$0" "${0%/*}/xelatex"
                    fi
                done
                ;;
            *) exit 94 ;;
        esac
        ;;
    kpsewhich)
        [ "$*" = '-engine=xetex -format=fmt xelatex.fmt' ] || exit 97
        case "${ZUFE_TEST_FORMAT_MISSING:-0}" in
            1) exit 1 ;;
            2) printf '%s/nonexistent.fmt\n' "$ZUFE_TEST_STATE" ;;
            *) printf '%s/xelatex.fmt\n' "$ZUFE_TEST_STATE" ;;
        esac
        ;;
    *) exit 95 ;;
esac
MOCK
chmod +x "$work/mock-tool"
for tool in tlmgr xelatex biber kpsewhich; do
    cp "$work/mock-tool" "$bin/$tool"
    printf '#!/bin/bash\nprintf "wrong toolchain selected\\n" >&2\nexit 96\n' > "$poison/$tool"
    chmod +x "$poison/$tool"
done

reset_state() {
    printf 'alpha\n' > "$ZUFE_TEST_STATE/installed"
    : > "$ZUFE_TEST_STATE/calls"
    : > "$ZUFE_TEST_STATE/mutations"
    export ZUFE_TEST_QUERY_FAIL=0 ZUFE_TEST_INSTALL_FAIL=0 ZUFE_TEST_BIBER_FAIL=0
    export ZUFE_TEST_FORMAT_MISSING=0
}

expect_status() {
    expected=$1
    shift
    set +e
    PATH="$poison:/usr/bin:/bin" /bin/bash "$installer" "$@" > "$work/output" 2>&1
    actual=$?
    set -e
    if [ "$actual" -ne "$expected" ]; then
        cat "$work/output" >&2
        printf 'Expected exit %s, got %s: %s\n' "$expected" "$actual" "$*" >&2
        exit 1
    fi
}

no_mutation() {
    if [ -s "$ZUFE_TEST_STATE/mutations" ]; then
        printf 'Unexpected package mutation\n' >&2
        cat "$ZUFE_TEST_STATE/mutations" >&2
        exit 1
    fi
}

passed=0
pass() {
    passed=$((passed + 1))
    printf 'PASS %s\n' "$1"
}

reset_state
expect_status 1 --tex-bin "$bin" --check
no_mutation
grep -q biber "$work/output"
grep -q gamma "$work/output"
pass 'check reports missing packages without mutation'

reset_state
expect_status 0 --tex-bin "$bin" --dry-run
no_mutation
grep -q biber "$work/output"
grep -q gamma "$work/output"
pass 'dry-run previews missing packages without mutation'

reset_state
expect_status 0 --tex-bin "$bin"
[ "$(cat "$ZUFE_TEST_STATE/mutations")" = 'biber gamma xetex' ]
pass 'installs only missing packages using the explicit space-containing bin path'
expect_status 0 --tex-bin "$bin"
[ "$(wc -l < "$ZUFE_TEST_STATE/mutations" | tr -d ' ')" = 1 ]
expect_status 0 --tex-bin "$bin" --check
pass 'repeat installation and successful check are idempotent'

reset_state
expect_status 1 --tex-bin "$work/nonexistent toolchain" --check
no_mutation
pass 'explicit missing toolchain fails instead of falling back to PATH'

reset_state
mv "$bin/kpsewhich" "$bin/kpsewhich.saved"
expect_status 1 --tex-bin "$bin"
no_mutation
mv "$bin/kpsewhich.saved" "$bin/kpsewhich"
pass 'incomplete TeX toolchain fails before package installation'

reset_state
export ZUFE_TEST_QUERY_FAIL=1
expect_status 1 --tex-bin "$bin"
no_mutation
pass 'inventory-query failure cannot be treated as missing packages'

reset_state
export ZUFE_TEST_INSTALL_FAIL=1
expect_status 1 --tex-bin "$bin"
[ "$(cat "$ZUFE_TEST_STATE/installed")" = alpha ]
pass 'package installation failure propagates'

reset_state
printf 'biber\ngamma\nxetex\n' >> "$ZUFE_TEST_STATE/installed"
export ZUFE_TEST_BIBER_FAIL=1
expect_status 1 --tex-bin "$bin" --check
no_mutation
pass 'an installed but unusable Biber fails verification'

reset_state
printf 'biber\ngamma\nxetex\n' >> "$ZUFE_TEST_STATE/installed"
export ZUFE_TEST_FORMAT_MISSING=1
expect_status 1 --tex-bin "$bin" --check
no_mutation
export ZUFE_TEST_FORMAT_MISSING=2
expect_status 1 --tex-bin "$bin" --check
no_mutation
pass 'missing XeLaTeX format fails even when all packages and executables exist'

reset_state
rm "$bin/biber" "$bin/xelatex"
expect_status 0 --tex-bin "$bin"
[ -x "$bin/biber" ]
[ -x "$bin/xelatex" ]
pass 'missing XeLaTeX and Biber can be installed before final executable validation'

reset_state
expect_status 2 --check --dry-run --tex-bin "$bin"
no_mutation
expect_status 2 --unsupported
no_mutation
pass 'invalid or conflicting arguments fail without mutation'

printf 'All %s installer behavior checks passed.\n' "$passed"
