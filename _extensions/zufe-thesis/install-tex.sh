#!/bin/bash
# SPDX-License-Identifier: AGPL-3.0-or-later
# Optional manual setup; never invoked by extension installation or rendering.
set -euo pipefail

usage() {
    cat <<'USAGE'
用法：bash install-tex.sh [--check | --dry-run] [--tex-bin DIR]
  默认          用 tlmgr 安装清单中缺少的宏包及其依赖
  --check       只检查本地宏包、命令和格式文件；缺少依赖时返回非零状态
  --dry-run     只显示目标环境及拟执行的安装命令，不安装、不联网
  --tex-bin DIR 指定 TeX 的 bin 目录，覆盖自动探测
  --help        显示帮助

支持 macOS/Linux（含安装 Linux TeX 环境的 WSL），需要 Bash 和现有 TeX Live。
默认优先选择 Quarto 标准位置的 TinyTeX，其次选择 PATH 中的 tlmgr。
不安装整套 TeX、不自动提权、不更换镜像、不升级已有宏包。
USAGE
}

fail() { printf '错误：%s\n' "$*" >&2; exit 1; }
bad_argument() { printf '参数错误：%s\n' "$*" >&2; usage >&2; exit 2; }

mode=install
tex_bin=
while [ "$#" -gt 0 ]; do
    case "$1" in
        --check|--dry-run)
            [ "$mode" = install ] || bad_argument '不能同时指定多个运行模式。'
            mode=${1#--}
            shift ;;
        --tex-bin)
            [ "$#" -ge 2 ] && [ -n "$2" ] || bad_argument '--tex-bin 需要目录。'
            tex_bin=$2
            shift 2 ;;
        --help|-h) usage; exit 0 ;;
        *) bad_argument "未知参数：$1" ;;
    esac
done

case "$(uname -s)" in
    Darwin) tiny_bin="${HOME}/Library/TinyTeX/bin/universal-darwin" ;;
    Linux)
        architecture=$(uname -m)
        [ "$architecture" != arm64 ] || architecture=aarch64
        tiny_bin="${HOME}/.TinyTeX/bin/${architecture}-linux" ;;
    *) fail '此 .sh 脚本支持 macOS/Linux。Windows 原生环境请使用 TeX Live Manager 安装同目录清单中的包。' ;;
esac
if [ -z "$tex_bin" ]; then
    if [ -x "$tiny_bin/tlmgr" ]; then
        tex_bin=$tiny_bin
    elif manager=$(command -v tlmgr); then
        tex_bin=$(dirname "$manager")
    else
        fail '找不到 tlmgr。请先安装 TeX Live/MacTeX，或运行 quarto install tinytex。'
    fi
fi
[ -d "$tex_bin" ] || fail "TeX bin 目录不存在：$tex_bin"
tex_bin=$(cd "$tex_bin" && pwd)
for tool in tlmgr kpsewhich; do
    [ -x "$tex_bin/$tool" ] || fail "TeX 环境不完整：缺少 $tex_bin/$tool"
done
export PATH="$tex_bin:$PATH"
printf '目标 TeX 环境：%s\n' "$tex_bin"

script_dir=$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)
manifest="$script_dir/tex-packages.txt"
[ -r "$manifest" ] || fail "缺少宏包清单：$manifest"
packages=()
while IFS= read -r line || [ -n "$line" ]; do
    line=${line%%#*}
    line="${line#"${line%%[![:space:]]*}"}"
    line="${line%"${line##*[![:space:]]}"}"
    [ -n "$line" ] || continue
    [[ $line =~ ^[a-z0-9][a-z0-9+._-]*$ ]] || fail "宏包清单必须每行一个包名：$line"
    packages+=("$line")
done < "$manifest"
[ "${#packages[@]}" -gt 0 ] || fail '宏包清单为空。'

read_missing() {
    local installed package
    installed=$("$tex_bin/tlmgr" info --only-installed --data name) || fail '无法读取本地 TeX 包清单；请检查 tlmgr 和 Perl 环境。'
    missing=()
    for package in "${packages[@]}"; do
        case $'\n'"$installed"$'\n' in
            *$'\n'"$package"$'\n'*) ;;
            *) missing+=("$package") ;;
        esac
    done
}
read_missing
printf '清单共 %s 个宏包，缺少 %s 个。\n' "${#packages[@]}" "${#missing[@]}"
if [ "${#missing[@]}" -gt 0 ]; then
    printf '缺少：%s\n' "${missing[*]}"
fi
if [ "$mode" = dry-run ]; then
    if [ "${#missing[@]}" -gt 0 ]; then
        printf '拟执行：'
        printf '%q ' "$tex_bin/tlmgr" install "${missing[@]}"
        printf '\n'
    fi
    exit 0
fi
if [ "${#missing[@]}" -gt 0 ]; then
    [ "$mode" != check ] || exit 1
    if ! "$tex_bin/tlmgr" install "${missing[@]}"; then
        fail '安装失败。请检查上方 tlmgr 的网络、权限、年度仓库或基础工具版本提示；脚本不会自动提权或更新整套环境。'
    fi
    read_missing
    [ "${#missing[@]}" -eq 0 ] || fail "安装后仍缺少：${missing[*]}"
fi
for tool in xelatex biber kpsewhich; do
    [ -x "$tex_bin/$tool" ] || fail "缺少命令：$tex_bin/$tool。请检查对应宏包及 TeX 命令链接。"
    "$tex_bin/$tool" --version >/dev/null 2>&1 || fail "命令无法运行：$tex_bin/$tool"
done
format_file=$("$tex_bin/kpsewhich" -engine=xetex -format=fmt xelatex.fmt) || fail '找不到 XeLaTeX 格式文件。请检查 tlmgr 安装日志，修复基础工具版本后运行 fmtutil-sys --byfmt xelatex。'
[ -f "$format_file" ] || fail "XeLaTeX 格式文件不存在：$format_file"
printf '依赖检查通过。请在论文根目录执行 quarto render index.qmd --to zufe-thesis-pdf 验证实际渲染。\n'
