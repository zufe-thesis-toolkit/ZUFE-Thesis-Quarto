#!/bin/bash
# SPDX-License-Identifier: AGPL-3.0-or-later
# macOS cohort setup: system TeX + user TEXMF + Homebrew Biber.
set -euo pipefail

usage() {
    cat <<'USAGE'
用法：bash install-tex.sh [--check | --dry-run] [--tex-bin DIR]
  默认          补装缺失的必要宏包到用户 TEXMF，按扩展字体清单试编译中文与参考文献
  --check       检查实际资源并试编译；不安装、不联网
  --dry-run     只显示环境、缺项及拟执行的命令
  --tex-bin DIR 指定系统 TeX 的 bin 目录（默认 /Library/TeX/texbin）
  --help        显示帮助

本脚本按 macOS 工作流维护：Quarto + BasicTeX/MacTeX + Homebrew Biber。
宏包由 tlmgr --usermode 管理，默认目录为 ~/Library/texmf；尊重 TEXMFHOME。
基础软件与有权使用的字体需先准备；脚本不使用 sudo、不升级已有软件、不下载字体。
字体遵循扩展的 fonts.lock.json；支持 ZUFE_FONT_DIR、ZUFE_FONT_LOCK、ZUFE_FONT_PYTHON。
试编译每条命令限时 120 秒；可用 ZUFE_TEX_PROBE_TIMEOUT 设置正整数秒数。
USAGE
}
fail() { printf '错误：%s\n' "$*" >&2; exit 1; }
bad_argument() { printf '参数错误：%s\n' "$*" >&2; usage >&2; exit 2; }
print_command() { printf '  '; printf '%q ' "$@"; printf '\n'; }

mode=install
tex_bin=/Library/TeX/texbin
explicit_bin=false
while [ "$#" -gt 0 ]; do
    case "$1" in
        --check|--dry-run)
            [ "$mode" = install ] || bad_argument '不能同时指定多个运行模式。'
            mode=${1#--}; shift ;;
        --tex-bin)
            [ "$#" -ge 2 ] && [ -n "$2" ] || bad_argument '--tex-bin 需要目录。'
            tex_bin=$2; explicit_bin=true; shift 2 ;;
        --help|-h) usage; exit 0 ;;
        *) bad_argument "未知参数：$1" ;;
    esac
done
probe_timeout=${ZUFE_TEX_PROBE_TIMEOUT-120}
[[ $probe_timeout =~ ^[1-9][0-9]*$ ]] && [ "${#probe_timeout}" -le 6 ] || bad_argument 'ZUFE_TEX_PROBE_TIMEOUT 必须是 1 至 999999 的整数秒数。'
[ "$(uname -s)" = Darwin ] || fail '此安装脚本按 macOS 的 BasicTeX + 用户宏包 + Homebrew Biber 工作流维护。'
[ -d "$tex_bin" ] || fail '找不到系统 TeX。请先安装 BasicTeX：brew install --cask basictex，然后重新打开终端。'
tex_bin=$(cd "$tex_bin" && pwd)
for tool in tlmgr xelatex kpsewhich; do
    [ -x "$tex_bin/$tool" ] || fail "系统 TeX 不完整：缺少 $tex_bin/$tool；请检查 BasicTeX/MacTeX 安装。"
    "$tex_bin/$tool" --version >/dev/null 2>&1 || fail "命令无法运行：$tex_bin/$tool"
done
# 保证默认检查的引擎与 Quarto 从 PATH 找到的引擎一致。
if [ "$explicit_bin" = false ]; then
    active_xelatex=$(command -v xelatex || true)
    [ -n "$active_xelatex" ] && [ "$active_xelatex" -ef "$tex_bin/xelatex" ] || fail 'PATH 中的 XeLaTeX 与系统 TeX 不一致；请将 /Library/TeX/texbin 加入 PATH 并重新打开终端。'
fi
quarto=$(command -v quarto) || fail '找不到 Quarto；请先运行 brew install --cask quarto。'
"$quarto" --version >/dev/null 2>&1 || fail 'Quarto 无法运行。'
font_python=${ZUFE_FONT_PYTHON:-}
if [ -z "$font_python" ]; then
    for candidate in python3 python; do
        if command -v "$candidate" >/dev/null 2>&1 && "$candidate" -c 'import sys; sys.exit(0 if sys.version_info >= (3, 10) else 1)' >/dev/null 2>&1; then
            font_python=$(command -v "$candidate"); break
        fi
    done
fi
[ -n "$font_python" ] && "$font_python" -c 'import sys; sys.exit(0 if sys.version_info >= (3, 10) else 1)' >/dev/null 2>&1 || fail '字体加载需要 Python 3.10+；请先运行 brew install python，或设置 ZUFE_FONT_PYTHON。'
# 切换到探针目录后，解释器和用户提供的相对路径仍指向原位置。
font_python=$(command -v "$font_python") || fail '找不到指定的字体 Python。'
case "$font_python" in /*) ;; *) font_python="$PWD/$font_python" ;; esac
brew=$(command -v brew) || fail '找不到 Homebrew；请先安装 Homebrew，再运行 brew install biber。'
biber_prefix=$(HOMEBREW_NO_AUTO_UPDATE=1 "$brew" --prefix biber) || fail '无法定位 Homebrew Biber；请先运行 brew install biber。'
biber="$biber_prefix/bin/biber"
[ -x "$biber" ] || fail '缺少 Homebrew Biber；请先运行 brew install biber。'
active_biber=$(command -v biber || true)
[ -n "$active_biber" ] && [ "$active_biber" -ef "$biber" ] || fail 'PATH 中的 Biber 与 Homebrew Biber 不一致；请先将 Homebrew 的 bin 目录加入 PATH。'
"$biber" --version >/dev/null 2>&1 || fail "Homebrew Biber 无法运行：$biber"
export PATH="$tex_bin:$PATH"

tex_root=$("$tex_bin/kpsewhich" -var-value=TEXMFROOT) || fail '无法读取系统 TeX 根目录。'
texmf_home=$("$tex_bin/kpsewhich" -var-value=TEXMFHOME) || fail '无法读取用户 TEXMF 目录。'
case "$texmf_home" in /*) ;; *) fail "TEXMFHOME 必须是单个绝对路径：$texmf_home" ;; esac
case "$texmf_home" in *:*|*'{'*|*'}'*) fail 'TEXMFHOME 必须是单个目录，不能是路径列表或展开表达式。' ;; esac
[ "$texmf_home" != / ] || fail 'TEXMFHOME 不能是文件系统根目录。'
# 新用户树尚未创建时，也必须解析父目录中的符号链接。
resolve_tree() {
    local tree=$1 suffix= component parent resolved
    while [ ! -d "$tree" ]; do
        [ ! -e "$tree" ] && [ ! -L "$tree" ] || fail "目录路径不可解析：$tree"
        component=$(basename "$tree")
        case "$component" in .|..) fail "未创建的目录请使用不含 . 或 .. 的路径：$1" ;; esac
        suffix="/$component$suffix"
        parent=$(dirname "$tree")
        [ "$parent" != "$tree" ] || fail "找不到已存在的父目录：$1"
        tree=$parent
    done
    resolved=$(cd "$tree" && pwd -P) || fail "无法进入用户目录的已有父目录：$tree"
    resolved="${resolved%/}$suffix"
    printf '%s\n' "${resolved:-/}"
}
texmf_home=$(resolve_tree "$texmf_home")
[ "$texmf_home" != / ] || fail 'TEXMFHOME 不能解析为文件系统根目录。'
[ ! -d "$tex_root" ] || tex_root=$(cd "$tex_root" && pwd -P)
[ -n "$tex_root" ] || fail '系统 TeX 根目录为空。'
case "$texmf_home/" in "$tex_root/"*) fail 'TEXMFHOME 指向系统 TeX 内部；请改用自己的用户目录。' ;; esac
export TEXMFHOME="$texmf_home"
printf '系统 TeX：%s\n用户宏包目录：%s\nHomebrew Biber：%s\n' "$tex_root" "$texmf_home" "$biber"

script_dir=$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)
font_loader="$script_dir/font_lock.py"
[ -r "$font_loader" ] || fail "缺少字体加载器：$font_loader"
font_manifest=${ZUFE_FONT_LOCK:-$script_dir/fonts.lock.json}
font_directory=${ZUFE_FONT_DIR:-$script_dir/zufe-quarto-assets/fonts}
case "$font_manifest" in /*) ;; *) font_manifest="$PWD/$font_manifest" ;; esac
case "$font_directory" in /*) ;; *) font_directory="$PWD/$font_directory" ;; esac
manifest="$script_dir/tex-packages.txt"
[ -r "$manifest" ] || fail "缺少宏包清单：$manifest"
packages=(); scopes=(); resources=()
while IFS= read -r line || [ -n "$line" ]; do
    line=${line%%#*}
    [ -n "${line//[[:space:]]/}" ] || continue
    read -r package scope files extra <<< "$line"
    [[ $package =~ ^[a-z0-9][a-z0-9+._-]*$ ]] && [ -z "$extra" ] || fail "无效宏包清单行：$line"
    case "$scope" in
        system) [ "$files" = - ] || fail "系统工具不应配置宏包资源：$line" ;;
        required|optional) [[ $files =~ ^[A-Za-z0-9][A-Za-z0-9,._-]*$ ]] || fail "无效资源名称：$line" ;;
        *) fail "无效宏包用途：$line" ;;
    esac
    packages+=("$package"); scopes+=("$scope"); resources+=("$files")
done < "$manifest"
[ "${#packages[@]}" -gt 0 ] || fail '宏包清单为空。'

read_missing() {
    local i resource found resolved
    missing=(); optional=()
    for ((i=0; i<${#packages[@]}; i++)); do
        [ "${scopes[i]}" != system ] || continue
        found=true
        IFS=, read -r -a probes <<< "${resources[i]}"
        for resource in "${probes[@]}"; do
            resolved=$("$tex_bin/kpsewhich" "$resource" 2>/dev/null) || resolved=
            if [ -z "$resolved" ] || [ ! -f "$resolved" ]; then found=false; break; fi
        done
        if [ "$found" = false ]; then
            if [ "${scopes[i]}" = required ]; then missing+=("${packages[i]}"); else optional+=("${packages[i]}"); fi
        fi
    done
}
read_missing
printf '必要宏包缺失：%s 项。\n' "${#missing[@]}"
[ "${#missing[@]}" -eq 0 ] || printf '需要补装：%s\n' "${missing[*]}"
[ "${#optional[@]}" -eq 0 ] || printf '可选功能依赖未安装：%s（不阻止基础检查；启用对应功能时需补齐）。\n' "${optional[*]}"
format_file=$("$tex_bin/kpsewhich" -engine=xetex -format=fmt xelatex.fmt) || format_file=
manager=("$tex_bin/tlmgr" --usermode --usertree "$texmf_home")
# 初始化需读取系统数据库；--usermode 会先读取尚未存在的用户数据库。
# 此动作只创建指定用户树，日志也不写入系统目录。
initializer=("$tex_bin/tlmgr" --package-logfile /dev/null --command-logfile /dev/null --usertree "$texmf_home" init-usertree)
if [ "$mode" = dry-run ]; then
    if [ "${#missing[@]}" -gt 0 ]; then
        [ -f "$texmf_home/tlpkg/texlive.tlpdb" ] || print_command "${initializer[@]}"
        print_command "${manager[@]}" install "${missing[@]}"
    fi
    if [ ! -f "$format_file" ] || [ "${#missing[@]}" -gt 0 ]; then
        print_command "$tex_bin/fmtutil-user" --byfmt xelatex
    fi
    printf '随后将在临时目录按扩展字体清单试编译中文、公式及参考文献；本次未执行。\n'
    exit 0
fi
installed_packages=false
if [ "${#missing[@]}" -gt 0 ]; then
    [ "$mode" != check ] || fail '必要宏包缺失；去掉 --check 后会仅补装到上方用户目录。'
    if [ ! -f "$texmf_home/tlpkg/texlive.tlpdb" ]; then
        "${initializer[@]}" || fail '用户宏包目录初始化失败；请检查目录权限与上方 TeX Live 提示。'
    fi
    "${manager[@]}" install "${missing[@]}" || fail '用户模式补包失败；请检查上方网络、年度仓库或基础工具提示。脚本不会切换到系统安装或自动升级。'
    installed_packages=true
    read_missing
    [ "${#missing[@]}" -eq 0 ] || fail "补装后仍找不到必要资源：${missing[*]}"
fi
if [ ! -f "$format_file" ] || [ "$installed_packages" = true ]; then
    [ "$mode" != check ] || fail '缺少 XeLaTeX 格式文件；去掉 --check 后会用 fmtutil-user 在用户目录生成。'
    [ -x "$tex_bin/fmtutil-user" ] || fail '缺少 fmtutil-user；请检查系统 TeX 的基础工具。'
    printf '正在生成用户 XeLaTeX 格式，使其与当前宏包保持一致。\n'
    "$tex_bin/fmtutil-user" --byfmt xelatex || fail '用户格式生成失败；请检查基础工具和用户宏包的版本配合。'
    format_file=$("$tex_bin/kpsewhich" -engine=xetex -format=fmt xelatex.fmt) || format_file=
    [ -f "$format_file" ] || fail '格式生成后仍找不到 xelatex.fmt。'
fi

# 不读取论文源文件；用固定本地小样验证实际生效的宏包和 Biber 配合。
probe_dir=$(mktemp -d "${TMPDIR:-/tmp}/zufe-tex-check.XXXXXX")
cleanup() {
    local status=$?
    if [ "$status" -eq 0 ]; then rm -r -- "$probe_dir"; else printf '检查日志保留在：%s\n' "$probe_dir" >&2; fi
}
trap cleanup EXIT
cat > "$probe_dir/probe.bib" <<'BIB'
@book{zufeprobe, author={Knuth, Donald E.}, title={The TeXbook}, year={1984}, publisher={Addison-Wesley}}
BIB
cat > "$probe_dir/probe.tex" <<'TEX'
\documentclass[UTF8,fontset=none]{ctexart}
\input{probe-fonts.tex}
\usepackage{amsmath}
\usepackage[backend=biber,style=gb7714-2015]{biblatex}
\addbibresource{probe.bib}
\begin{document}
{\songti 中文正文检查。}{\heiti 标题黑体检查。}{\kaishu 摘要楷体检查。}
{\fangsong 仿宋检查。}{\lishu 隶书检查。}公式 $E=mc^2$。文献引用\cite{zufeprobe}。
\printbibliography
\end{document}
TEX
probe_command() {
    local stage=$1 status=0
    shift
    printf '[probe] %s: start (timeout %ss)\n' "$stage" "$probe_timeout"
    # Perl is already required by TeX Live. A separate process group also contains
    # engine helpers, so a timed-out command cannot leave them running in CI.
    /usr/bin/perl - "$probe_timeout" "$probe_dir/$stage-sample.txt" "$@" <<'PERL' || status=$?
use strict;
use warnings;
use POSIX qw(WNOHANG);
my ($limit, $sample_path, @command) = @ARGV;
my $pid = fork();
defined $pid or die "Cannot start probe: $!\n";
if ($pid == 0) {
    setpgrp(0, 0) or die "Cannot isolate probe: $!\n";
    exec @command or die "Cannot run $command[0]: $!\n";
}
sub stop_probe {
    kill 'TERM', -$pid;
    select undef, undef, undef, 0.5;
    kill 'KILL', -$pid;
    waitpid($pid, 0);
}
$SIG{TERM} = sub { stop_probe(); exit 143; };
$SIG{INT} = sub { stop_probe(); exit 130; };
my ($status, $timed_out);
my $completed = eval {
    local $SIG{ALRM} = sub { $timed_out = 1; die "Probe exceeded ${limit}s: $command[0] (PID $pid)\n"; };
    alarm $limit;
    waitpid($pid, 0) == $pid or die "Cannot wait for probe: $!\n";
    $status = $?;
    alarm 0;
    1;
};
alarm 0;
if (!$completed) {
    print STDERR $@;
    # Bound sampling too; a failed diagnostic must not hide the timeout.
    if (-x '/usr/bin/sample') {
        my $sampler = fork();
        if (defined $sampler && $sampler == 0) {
            setpgrp(0, 0) or exit 1;
            exec '/usr/bin/sample', $pid, 3, '-file', $sample_path;
            exit 1;
        }
        if (defined $sampler) {
            my $done = 0;
            for (1 .. 5) {
                if (waitpid($sampler, WNOHANG) == $sampler) { $done = 1; last; }
                sleep 1;
            }
            if (!$done) { kill 'KILL', -$sampler; waitpid($sampler, 0); }
        }
    }
    stop_probe();
    exit($timed_out ? 124 : 1);
}
exit(($status & 127) ? 128 + ($status & 127) : $status >> 8);
PERL
    printf '[probe] %s: exit %s\n' "$stage" "$status"
    return "$status"
}
probe_latex() {
    probe_command "$1" "$tex_bin/xelatex" -shell-restricted -no-mktex=fmt -no-mktex=tfm -interaction=nonstopmode -halt-on-error probe.tex
}
probe_fonts() {
    probe_command fonts "$font_python" -c '
from pathlib import Path
import os, runpy, sys
loader = runpy.run_path(sys.argv[1])
report = loader["prepare"](Path(sys.argv[2]), Path(".quarto/fonts.used.json"), Path(sys.argv[3]), system=os.environ.get("ZUFE_FONT_NO_SYSTEM") != "1")
Path("probe-fonts.tex").write_text("\\input{" + report["tex"] + "}\n", encoding="utf-8")
' "$font_loader" "$font_manifest" "$font_directory"
}
if ! (cd "$probe_dir" && probe_fonts && probe_latex xelatex-1 && probe_command biber "$biber" probe && probe_latex xelatex-2 && probe_latex xelatex-3) 2>&1 | tee "$probe_dir/check.log"; then
    fail '试编译失败；请查看日志中的缺失字体、宏包或 BibLaTeX/Biber 兼容性信息。不会自动升级已有软件。'
fi
[ -s "$probe_dir/probe.pdf" ] && [ -s "$probe_dir/probe.bbl" ] || fail '试编译未生成完整 PDF 与文献结果。'
grep -Fq '\entry{zufeprobe}' "$probe_dir/probe.bbl" || fail '试编译的参考文献条目未生成。'
if grep -Eq 'Missing character:|Citation .*undefined|Reference .*undefined|There were undefined references|Please.*rerun Biber|Please.*run Biber' "$probe_dir/probe.log"; then
    fail '试编译仍有缺字或未解析引用；请查看 probe.log。'
fi
printf '基础检查通过：已使用扩展指定字体试排中文、公式和参考文献。\n请在论文根目录运行 quarto render index.qmd --to zufe-thesis-pdf 验证整篇论文。\n'
