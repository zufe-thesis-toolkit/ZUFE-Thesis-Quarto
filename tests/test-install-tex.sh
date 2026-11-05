#!/bin/bash
# Validate the local macOS policy without touching real TeX, Homebrew, or HOME.
set -eu

repository=$(cd "$(dirname "$0")/.." && pwd)
work=$(mktemp -d "${TMPDIR:-/tmp}/zufe installer tests.XXXXXX")
trap 'rm -rf "$work"' EXIT
installer="$work/extension with spaces/install-tex.sh"
tex_bin="$work/system TeX/bin"
commands="$work/mock commands"
brew_prefix="$work/Homebrew biber"
export ZUFE_TEST_STATE="$work/state" ZUFE_TEST_TEX_ROOT="$work/system TeX"
export ZUFE_TEST_BREW_PREFIX="$brew_prefix" TEXMFHOME="$work/user TEXMF"
export TMPDIR="$work/probes"
mkdir -p "$(dirname "$installer")" "$tex_bin" "$commands" "$brew_prefix/bin" "$ZUFE_TEST_STATE" "$TMPDIR"
export ZUFE_TEST_ALLOWED_ROOT=$(cd "$work" && pwd -P)
cp "$repository/_extensions/zufe-thesis/install-tex.sh" "$installer"
: > "$(dirname "$installer")/font_lock.py"
: > "$(dirname "$installer")/fonts.lock.json"
cat > "$(dirname "$installer")/tex-packages.txt" <<'MANIFEST'
# The system inventory deliberately does not own these user resources.
xetex system -
biber system -
alpha required alpha.sty
beta required beta.cls,beta.bbx
optional-supplement optional optional.sty
MANIFEST

cat > "$work/mock-tool" <<'MOCK'
#!/bin/bash
set -eu
name=${0##*/}
printf '%s %s\n' "$name" "$*" >> "$ZUFE_TEST_STATE/calls"
forbidden() {
    printf '%s %s\n' "$name" "$*" >> "$ZUFE_TEST_STATE/forbidden"
    exit 98
}
require_local_user_tree() {
    local parent=$TEXMFHOME physical
    while [ ! -d "$parent" ]; do parent=$(dirname "$parent"); done
    physical=$(builtin cd "$parent" && pwd -P) || forbidden 'unresolvable mock target'
    case "$physical/" in "$ZUFE_TEST_ALLOWED_ROOT/"*) ;; *) forbidden 'target outside temporary test tree' ;; esac
}
if [ "${1:-}" = --version ]; then
    printf '%s mock version\n' "$name"
    exit 0
fi
if [ "${ZUFE_TEST_PROBE_FAULT:-}" = "$name-hang" ]; then
    printf '%s\n' "$$" > "$ZUFE_TEST_STATE/probe-pids"
    pwd > "$ZUFE_TEST_STATE/probe-directory"
    # Both the command and a descendant ignore TERM to exercise group-wide KILL.
    trap '' TERM
    /bin/bash -c 'printf "%s\n" "$$" >> "$ZUFE_TEST_STATE/probe-pids"; exec sleep 60' &
    wait
fi
case "$name" in
    font-python)
        [ "${1:-}" = -c ] || forbidden "$@"
        if [ "$2" = 'import sys; sys.exit(0 if sys.version_info >= (3, 10) else 1)' ]; then
            [ "${ZUFE_TEST_PROBE_FAULT:-}" != python-old ] || exit 1
            exit 0
        fi
        [ "$#" = 5 ] && [ -f "$3" ] || forbidden "$@"
        case "$4:$5" in /*:/*) ;; *) forbidden 'font paths not absolute' ;; esac
        [ "${ZUFE_TEST_PROBE_FAULT:-}" != missing-font ] || { printf 'Missing required fonts: SimHei\n' >&2; exit 1; }
        mkdir -p .quarto/zufe-fonts/run-mock
        printf '%% mock bindings\n' > .quarto/zufe-fonts/run-mock/fonts.tex
        printf '\\input{.quarto/zufe-fonts/run-mock/fonts.tex}\n' > probe-fonts.tex
        ;;
    uname)
        case "${1:-}" in -m) printf 'arm64\n' ;; *) printf 'Darwin\n' ;; esac ;;
    quarto) forbidden "$@" ;;
    brew)
        [ "$*" = '--prefix biber' ] || forbidden "$@"
        [ "${HOMEBREW_NO_AUTO_UPDATE:-}" = 1 ] || forbidden 'automatic Homebrew update not disabled'
        printf '%s\n' "$ZUFE_TEST_BREW_PREFIX"
        ;;
    kpsewhich)
        case "$*" in
            -var-value=TEXMFROOT) printf '%s\n' "$ZUFE_TEST_TEX_ROOT" ;;
            -var-value=TEXMFHOME) printf '%s\n' "$TEXMFHOME" ;;
            '-engine=xetex -format=fmt xelatex.fmt')
                for base in "$TEXMFHOME" "$ZUFE_TEST_TEX_ROOT"; do
                    if [ -f "$base/web2c/xetex/xelatex.fmt" ]; then
                        printf '%s/web2c/xetex/xelatex.fmt\n' "$base"
                        exit 0
                    fi
                done
                exit 1
                ;;
            *)
                [ "$#" = 1 ] || forbidden "$@"
                for base in "$TEXMFHOME" "$ZUFE_TEST_TEX_ROOT"; do
                    if [ -f "$base/tex/latex/$1" ]; then
                        printf '%s/tex/latex/%s\n' "$base" "$1"
                        exit 0
                    fi
                done
                exit 1
                ;;
        esac
        ;;
    tlmgr)
        require_local_user_tree
        if [ "${1:-}" = --package-logfile ]; then
                [ "$#" = 7 ] && [ "$2" = /dev/null ] && [ "$3" = --command-logfile ] && [ "$4" = /dev/null ] && [ "$5" = --usertree ] && [ "$6" = "$TEXMFHOME" ] && [ "$7" = init-usertree ] || forbidden "$@"
                printf 'user-init\n' >> "$ZUFE_TEST_STATE/mutations"
                [ "${ZUFE_TEST_INIT_FAIL:-0}" = 0 ] || exit 41
                mkdir -p "$TEXMFHOME/tlpkg"
                : > "$TEXMFHOME/tlpkg/texlive.tlpdb"
                exit 0
        fi
        [ "${1:-}" = --usermode ] && [ "${2:-}" = --usertree ] && [ "${3:-}" = "$TEXMFHOME" ] || forbidden "$@"
        shift 3
        case "${1:-}" in
            init-usertree)
                printf 'Cannot initialize user mode before the user database exists\n' >&2
                exit 47
                ;;
            install)
                shift
                printf 'user-install %s\n' "$*" >> "$ZUFE_TEST_STATE/mutations"
                [ "${ZUFE_TEST_INSTALL_FAIL:-0}" = 0 ] || exit 42
                [ "${ZUFE_TEST_INSTALL_NO_EFFECT:-0}" = 0 ] || exit 0
                mkdir -p "$TEXMFHOME/tex/latex"
                for package in "$@"; do
                    case "$package" in
                        alpha) : > "$TEXMFHOME/tex/latex/alpha.sty" ;;
                        beta) : > "$TEXMFHOME/tex/latex/beta.cls"; : > "$TEXMFHOME/tex/latex/beta.bbx" ;;
                        *) forbidden install "$package" ;;
                    esac
                done
                ;;
            *) forbidden "$@" ;;
        esac
        ;;
    fmtutil-user)
        [ "$*" = '--byfmt xelatex' ] || forbidden "$@"
        require_local_user_tree
        printf 'user-format\n' >> "$ZUFE_TEST_STATE/mutations"
        [ "${ZUFE_TEST_FORMAT_FAIL:-0}" = 0 ] || exit 43
        mkdir -p "$TEXMFHOME/web2c/xetex"
        : > "$TEXMFHOME/web2c/xetex/xelatex.fmt"
        ;;
    xelatex)
        [ -f probe.tex ] && [ -f probe-fonts.tex ] || forbidden "$@"
        grep -Fq '\documentclass[UTF8,fontset=none]{ctexart}' probe.tex || forbidden 'automatic CTeX font selection'
        grep -Fq '\input{probe-fonts.tex}' probe.tex || forbidden 'font bindings not used'
        case " $* " in *' -shell-restricted '*) ;; *) forbidden "$@" ;; esac
        case " $* " in *' -no-shell-escape '*|*' -shell-escape '*) forbidden "$@" ;; esac
        case " $* " in *' -no-mktex=fmt '*) ;; *) forbidden "$@" ;; esac
        case " $* " in *' -no-mktex=tfm '*) ;; *) forbidden "$@" ;; esac
        [ "${ZUFE_TEST_PROBE_FAULT:-}" != xelatex-fail ] || exit 44
        printf 'This is XeTeX mock\n' > probe.log
        printf '<bcf:controlfile/>\n' > probe.bcf
        printf '%%PDF-1.7 mock\n' > probe.pdf
        case "${ZUFE_TEST_PROBE_FAULT:-}" in
            empty-pdf) : > probe.pdf ;;
            undefined) printf 'LaTeX Warning: There were undefined references.\n' >> probe.log ;;
            missing-glyph) printf 'Missing character: There is no X in font mock\n' >> probe.log ;;
        esac
        ;;
    biber)
        [ "$*" = probe ] || forbidden "$@"
        if [ "${ZUFE_TEST_PROBE_FAULT:-}" = biber-incompatible ]; then
            printf 'ERROR - Found biblatex control file version 3.11, expected version 3.10\n' >&2
            exit 45
        fi
        key=$(sed -n 's/^[[:space:]]*@[^{]*{\([^,]*\),.*/\1/p' probe.bib | head -n 1)
        [ -n "$key" ] || exit 46
        [ "${ZUFE_TEST_PROBE_FAULT:-}" != wrong-bibkey ] || key=unrelated-key
        printf '\\entry{%s}{book}{}\n' "$key" > probe.bbl
        [ "${ZUFE_TEST_PROBE_FAULT:-}" != empty-bbl ] || : > probe.bbl
        ;;
    *) forbidden "$@" ;;
esac
MOCK
chmod +x "$work/mock-tool"
for tool in tlmgr xelatex kpsewhich fmtutil-user; do cp "$work/mock-tool" "$tex_bin/$tool"; done
for tool in uname quarto brew sudo curl wget fmtutil-sys font-python; do cp "$work/mock-tool" "$commands/$tool"; done
cp "$work/mock-tool" "$brew_prefix/bin/biber"
ln -s "$brew_prefix/bin/biber" "$commands/biber"
base_path="$commands:/usr/bin:/bin"

reset_state() {
    rm -rf "$TEXMFHOME" "$ZUFE_TEST_TEX_ROOT/tex" "$ZUFE_TEST_TEX_ROOT/web2c"
    mkdir -p "$TEXMFHOME/tex/latex" "$TEXMFHOME/tlpkg" "$ZUFE_TEST_TEX_ROOT/tex/latex" "$ZUFE_TEST_TEX_ROOT/web2c/xetex"
    : > "$TEXMFHOME/tlpkg/texlive.tlpdb"
    : > "$TEXMFHOME/tex/latex/beta.cls"
    : > "$TEXMFHOME/tex/latex/beta.bbx"
    : > "$ZUFE_TEST_TEX_ROOT/tex/latex/alpha.sty"
    : > "$ZUFE_TEST_TEX_ROOT/web2c/xetex/xelatex.fmt"
    : > "$ZUFE_TEST_STATE/calls"
    : > "$ZUFE_TEST_STATE/mutations"
    : > "$ZUFE_TEST_STATE/forbidden"
    export ZUFE_TEST_INIT_FAIL=0 ZUFE_TEST_INSTALL_FAIL=0 ZUFE_TEST_INSTALL_NO_EFFECT=0
    export ZUFE_TEST_FORMAT_FAIL=0 ZUFE_TEST_PROBE_FAULT=
    unset ZUFE_TEX_PROBE_TIMEOUT ZUFE_FONT_DIR ZUFE_FONT_LOCK ZUFE_FONT_NO_SYSTEM
    export ZUFE_FONT_PYTHON="$commands/font-python"
    test_path=$base_path
}

system_fingerprint() { find "$ZUFE_TEST_TEX_ROOT" -type f -exec cksum {} \; | sort; }
expect_status() {
    expected=$1
    shift
    system_before=$(system_fingerprint)
    set +e
    PATH="$test_path" /bin/bash "$installer" "$@" > "$work/output" 2>&1
    actual=$?
    set -e
    if [ "$actual" -ne "$expected" ]; then
        cat "$work/output" "$ZUFE_TEST_STATE/calls" >&2
        printf 'Expected exit %s, got %s: %s\n' "$expected" "$actual" "$*" >&2
        exit 1
    fi
    [ ! -s "$ZUFE_TEST_STATE/forbidden" ] || { cat "$ZUFE_TEST_STATE/forbidden" >&2; exit 1; }
    [ "$(system_fingerprint)" = "$system_before" ] || { printf 'System TeX tree changed\n' >&2; exit 1; }
}
no_mutation() { [ ! -s "$ZUFE_TEST_STATE/mutations" ]; }
passed=0
pass() { passed=$((passed + 1)); printf 'PASS %s\n' "$1"; }

reset_state
expect_status 0 --tex-bin "$tex_bin" --check
no_mutation
grep -q '^biber probe$' "$ZUFE_TEST_STATE/calls"
[ "$(grep -c '^xelatex .*probe.tex' "$ZUFE_TEST_STATE/calls")" = 3 ]
pass 'system TeX + user resources + Homebrew Biber passes an actual local probe'

reset_state
export ZUFE_TEST_PROBE_FAULT=missing-font
expect_status 1 --tex-bin "$tex_bin" --check
no_mutation
grep -q 'Missing required fonts: SimHei' "$work/output"
! grep -q '^xelatex .*probe.tex' "$ZUFE_TEST_STATE/calls"
pass 'missing thesis fonts stop before TeX rather than passing an unrelated CTeX font probe'

reset_state
export ZUFE_TEST_PROBE_FAULT=python-old
expect_status 1 --tex-bin "$tex_bin" --check
no_mutation
grep -q 'Python 3.10+' "$work/output"
export ZUFE_TEST_PROBE_FAULT= ZUFE_FONT_PYTHON="$work/no-python"
expect_status 1 --tex-bin "$tex_bin"
no_mutation
pass 'missing or unsupported font Python fails before package installation'

reset_state
export ZUFE_FONT_DIR='relative fonts' ZUFE_FONT_LOCK='relative fonts.lock.json'
expect_status 0 --tex-bin "$tex_bin" --check
no_mutation
grep -Fq "$PWD/relative fonts.lock.json $PWD/relative fonts" "$ZUFE_TEST_STATE/calls"
pass 'custom relative font paths keep their caller-directory meaning inside the temporary probe'

reset_state
expect_status 0 --tex-bin "$tex_bin"
no_mutation
grep -q optional-supplement "$work/output"
pass 'missing optional resources do not block or trigger installation'

reset_state
rm "$TEXMFHOME/tex/latex/beta.bbx"
expect_status 1 --tex-bin "$tex_bin" --check
no_mutation
expect_status 0 --tex-bin "$tex_bin" --dry-run
no_mutation
grep -q 'fmtutil-user' "$work/output"
! grep -q '^biber probe$' "$ZUFE_TEST_STATE/calls"
pass 'check/dry-run report a missing required resource without mutation, probe, or network'

reset_state
rm "$TEXMFHOME/tex/latex/beta.bbx" "$TEXMFHOME/tlpkg/texlive.tlpdb"
expect_status 0 --tex-bin "$tex_bin"
[ "$(cat "$ZUFE_TEST_STATE/mutations")" = "$(printf 'user-init\nuser-install beta\nuser-format')" ]
[ -f "$TEXMFHOME/tex/latex/beta.bbx" ]
[ -f "$TEXMFHOME/web2c/xetex/xelatex.fmt" ]
pass 'missing user packages are installed and the existing XeLaTeX format is rebuilt for them'
: > "$ZUFE_TEST_STATE/mutations"
expect_status 0 --tex-bin "$tex_bin"
no_mutation
pass 'a complete environment neither initializes, installs, nor rebuilds formats again'

reset_state
rm "$ZUFE_TEST_TEX_ROOT/web2c/xetex/xelatex.fmt"
expect_status 1 --tex-bin "$tex_bin" --check
no_mutation
expect_status 0 --tex-bin "$tex_bin" --dry-run
no_mutation
expect_status 0 --tex-bin "$tex_bin"
[ "$(cat "$ZUFE_TEST_STATE/mutations")" = user-format ]
[ -f "$TEXMFHOME/web2c/xetex/xelatex.fmt" ]
pass 'missing format is only rebuilt with fmtutil-user in install mode'

reset_state
mv "$brew_prefix/bin/biber" "$brew_prefix/bin/biber.saved"
expect_status 1 --tex-bin "$tex_bin" --check
no_mutation
grep -q 'brew install biber' "$work/output"
expect_status 1 --tex-bin "$tex_bin"
no_mutation
expect_status 1 --tex-bin "$tex_bin" --dry-run
no_mutation
mv "$brew_prefix/bin/biber.saved" "$brew_prefix/bin/biber"
pass 'missing Biber remains a manual prerequisite and never invokes brew install/upgrade'

reset_state
for tool in brew quarto; do
    mv "$commands/$tool" "$commands/$tool.saved"
    expect_status 1 --tex-bin "$tex_bin" --check
    no_mutation
    mv "$commands/$tool.saved" "$commands/$tool"
done
pass 'missing Homebrew or Quarto fails without installing base software'

reset_state
mkdir -p "$work/wrong Biber/bin"
cp "$work/mock-tool" "$work/wrong Biber/bin/biber"
test_path="$work/wrong Biber/bin:$base_path"
expect_status 1 --tex-bin "$tex_bin" --check
no_mutation
pass 'a different PATH Biber cannot masquerade as the selected Homebrew executable'

reset_state
export ZUFE_TEST_PROBE_FAULT=biber-incompatible
expect_status 1 --tex-bin "$tex_bin" --check
no_mutation
expect_status 1 --tex-bin "$tex_bin"
no_mutation
pass 'biblatex/Biber incompatibility fails without automatic upgrading'

for fault in xelatex-fail empty-pdf empty-bbl wrong-bibkey undefined missing-glyph; do
    reset_state
    export ZUFE_TEST_PROBE_FAULT=$fault
    expect_status 1 --tex-bin "$tex_bin" --check
    no_mutation
done
pass 'probe validates artifacts, citation key, and diagnostics in addition to exit codes'

for tool in xelatex biber; do
    reset_state
    export ZUFE_TEST_PROBE_FAULT="$tool-hang" ZUFE_TEX_PROBE_TIMEOUT=1
    timeout_started=$SECONDS
    expect_status 1 --tex-bin "$tex_bin" --check
    no_mutation
    [ "$((SECONDS - timeout_started))" -lt 12 ]
    grep -q 'Probe exceeded 1s:' "$work/output"
    grep -q "\[probe\] $tool.*: exit 124" "$work/output"
    [ "$(grep -c '^xelatex .*probe.tex' "$ZUFE_TEST_STATE/calls")" = 1 ]
    if [ "$tool" = xelatex ]; then ! grep -q '^biber probe$' "$ZUFE_TEST_STATE/calls"; fi
    probe_directory=$(cat "$ZUFE_TEST_STATE/probe-directory")
    [ -s "$probe_directory/check.log" ]
    grep -q 'Probe exceeded 1s:' "$probe_directory/check.log"
    while IFS= read -r pid; do
        if kill -0 "$pid" 2>/dev/null; then
            # An orphan zombie may await the host reaper, but must not execute.
            [ "$(ps -o stat= -p "$pid" | tr -d ' ')" = Z ] || {
                printf 'Timed-out probe left a running process: %s\n' "$pid" >&2
                exit 1
            }
        fi
    done < "$ZUFE_TEST_STATE/probe-pids"
done
pass 'hung XeLaTeX and Biber are bounded, stop their process groups and retain diagnostics'

reset_state
for timeout_value in 0 -1 1.5 invalid 1000000 ''; do
    export ZUFE_TEX_PROBE_TIMEOUT=$timeout_value
    expect_status 2 --tex-bin "$tex_bin" --check
    no_mutation
    ! grep -q '^xelatex .*probe.tex' "$ZUFE_TEST_STATE/calls"
done
pass 'invalid probe time limits fail before executing tools'

reset_state
rm "$TEXMFHOME/tex/latex/beta.bbx" "$TEXMFHOME/tlpkg/texlive.tlpdb"
export ZUFE_TEST_INIT_FAIL=1
expect_status 1 --tex-bin "$tex_bin"
! grep -q 'user-install' "$ZUFE_TEST_STATE/mutations"
pass 'failed user-tree initialization stops installation'

reset_state
rm "$TEXMFHOME/tex/latex/beta.bbx"
export ZUFE_TEST_INSTALL_FAIL=1
expect_status 1 --tex-bin "$tex_bin"
export ZUFE_TEST_INSTALL_FAIL=0 ZUFE_TEST_INSTALL_NO_EFFECT=1
expect_status 1 --tex-bin "$tex_bin"
pass 'failed or ineffective package installation cannot report success'

reset_state
rm "$ZUFE_TEST_TEX_ROOT/web2c/xetex/xelatex.fmt"
export ZUFE_TEST_FORMAT_FAIL=1
expect_status 1 --tex-bin "$tex_bin"
pass 'format rebuilding failure propagates'

reset_state
rm "$TEXMFHOME/tex/latex/beta.bbx"
export ZUFE_TEST_FORMAT_FAIL=1
expect_status 1 --tex-bin "$tex_bin"
[ "$(cat "$ZUFE_TEST_STATE/mutations")" = "$(printf 'user-install beta\nuser-format')" ]
! grep -q '^biber probe$' "$ZUFE_TEST_STATE/calls"
pass 'format rebuilding failure after a successful package install still fails the command'

reset_state
expect_status 1 --tex-bin "$work/missing TeX" --check
no_mutation
mv "$tex_bin/kpsewhich" "$tex_bin/kpsewhich.saved"
expect_status 1 --tex-bin "$tex_bin"
no_mutation
mv "$tex_bin/kpsewhich.saved" "$tex_bin/kpsewhich"
pass 'explicit invalid/incomplete TeX paths fail without fallback or mutation'

reset_state
saved_user_tree=$TEXMFHOME
mkdir -p "$ZUFE_TEST_TEX_ROOT/inside-user"
export TEXMFHOME="$ZUFE_TEST_TEX_ROOT/inside-user"
expect_status 1 --tex-bin "$tex_bin"
no_mutation
ln -s "$ZUFE_TEST_TEX_ROOT/inside-user" "$work/system-tree-link"
export TEXMFHOME="$work/system-tree-link"
expect_status 1 --tex-bin "$tex_bin"
no_mutation
ln -s "$ZUFE_TEST_TEX_ROOT" "$work/system-parent-link"
export TEXMFHOME="$work/system-parent-link/not-yet-created"
expect_status 1 --tex-bin "$tex_bin"
no_mutation
export TEXMFHOME=/
expect_status 1 --tex-bin "$tex_bin"
no_mutation
ln -s / "$work/filesystem-root-link"
export TEXMFHOME="$work/filesystem-root-link"
expect_status 1 --tex-bin "$tex_bin"
no_mutation
ln -s "$work/missing-target" "$work/dangling-user"
export TEXMFHOME="$work/dangling-user"
expect_status 1 --tex-bin "$tex_bin"
no_mutation
export TEXMFHOME="$work/not-yet-created/../unexpected-user-tree"
expect_status 1 --tex-bin "$tex_bin"
no_mutation
export TEXMFHOME=$saved_user_tree
pass 'TEXMFHOME cannot target the system tree, a symlink into it, or filesystem root'

reset_state
saved_user_tree=$TEXMFHOME
export TEXMFHOME="$saved_user_tree:$work/second-user-tree"
expect_status 1 --tex-bin "$tex_bin"
no_mutation
grep -q '路径列表或展开表达式' "$work/output"
export TEXMFHOME=$saved_user_tree
pass 'TEXMFHOME rejects colon-separated path lists'

reset_state
export TEXMFHOME="$work/{first,second}-user-tree"
expect_status 1 --tex-bin "$tex_bin"
no_mutation
grep -q '路径列表或展开表达式' "$work/output"
export TEXMFHOME=$saved_user_tree
pass 'TEXMFHOME rejects brace-expansion expressions'

reset_state
export ZUFE_TEST_UNENTERABLE_PARENT="$work/unenterable parent"
mkdir -p "$ZUFE_TEST_UNENTERABLE_PARENT"
export TEXMFHOME="$ZUFE_TEST_UNENTERABLE_PARENT/new-user-tree"
# 模拟 cd 失败，不依赖 chmod、执行用户权限或真实不可访问目录。
cd() {
    [ "${1:-}" != "$ZUFE_TEST_UNENTERABLE_PARENT" ] || return 1
    builtin cd "$@"
}
export -f cd
expect_status 1 --tex-bin "$tex_bin"
no_mutation
grep -q '无法进入用户目录的已有父目录' "$work/output"
unset -f cd
export TEXMFHOME=$saved_user_tree
pass 'an unenterable existing parent fails explicitly before creating a user tree'

reset_state
expect_status 2 --check --dry-run --tex-bin "$tex_bin"
no_mutation
expect_status 2 --unsupported
no_mutation
pass 'invalid arguments are rejected without mutation'

printf 'All %s installer behavior checks passed.\n' "$passed"
