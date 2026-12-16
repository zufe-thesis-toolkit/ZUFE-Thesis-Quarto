#!/bin/sh
# VS Code Server is supplied by Dev Containers after the image has been built.
for cli in "$HOME"/.vscode-server*/bin/*/bin/code-server*; do
    [ -x "$cli" ] || continue
    server=${cli%/bin/*}
    # Old Server versions may still be present after a VS Code update.
    for node in /proc/[0-9]*/exe; do
        [ "$node" -ef "$server/node" ] || continue
        data=${server%/bin/*}
        run() {
            seconds=$1
            shift
            timeout -k 5 "$seconds" "$cli" --server-data-dir "$data" "$@"
        }
        installed=$(run 10 --list-extensions) || break 2
        if printf '%s\n' "$installed" | grep -Fixq quarto.quarto; then exit 0; fi
        vsix=/opt/zufe/editor/quarto.vsix
        if [ -f "$vsix" ] && run 25 --install-extension "$vsix"; then exit 0; fi
        run 60 --install-extension quarto.quarto && exit 0
        break 2
    done
done
echo '请在容器的扩展面板中安装 Quarto，或联网后重新连接。' >&2
