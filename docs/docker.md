# Docker 使用

一个本地镜像 `zufe-quarto:local` 包含 Quarto、TeX、宏包、检查工具与指定字体，无需字体卷或宿主机字体。首次构建需要联网，字体下载约 60.1 MB；未变化的构建层会复用。**镜像、镜像归档及导出的构建缓存含字体，仅供本地使用，不得发布或分享。** 来源与许可见[依赖说明](dependency.md#字体与许可)。

## VS Code 预览

1. 安装并启动 [Docker Desktop](https://www.docker.com/products/docker-desktop/)，在 VS Code 安装 [Dev Containers](https://marketplace.visualstudio.com/items?itemName=ms-vscode-remote.remote-containers)。Linux 也可使用 Docker Engine。
2. 获取包含 Docker 配置的完整仓库分支或源码 ZIP，打开含 `.devcontainer/` 和 `.docker/` 的目录；扩展 Release ZIP 不含这些配置。
3. 运行 **Dev Containers: Reopen in Container**，等待镜像构建与 `quarto.quarto` 扩展安装完成。
4. 打开 `index.qmd`，点击 **Preview**。侧边显示 PDF，文件同时生成在 `_output/index.pdf`；不需要额外 PDF 插件。

日常修改论文无需重建。修改 Dockerfile 或依赖后运行 **Dev Containers: Rebuild Container**；关闭对应 VS Code 窗口会停止容器。字体已内置，启动不再下载；开发容器仍可联网，`vscode` 卷只保存编辑器组件缓存。

## 命令行

在仓库根目录执行，日常可去掉 `--build`：

```sh
docker compose -f .docker/compose.yaml run --build --rm render
```

其他入口可在服务名后追加 `quarto render other.qmd --to zufe-thesis-pdf`。`ZUFE_PROJECT_DIR` 指定写作目录，`ZUFE_QUARTO_IMAGE` 指定 CLI 镜像名。`run --rm` 删除本次容器，保留项目、PDF 和镜像。原生 Linux 非 UID 1000 的用户建议使用开发容器自动匹配 UID；容器终端直接运行 `quarto render index.qmd`。

### 断网验收

已有镜像可关闭网络渲染，远程字体来源不可用不影响它：

```sh
docker run --rm --init --network none \
  --mount "type=bind,source=$PWD,target=/work" zufe-quarto:local
```

## 维护与排错

- 首次下载失败：恢复网络后重新构建；失败步骤中的部分下载不会跨构建保留。字体异常先运行 `zufe-fonts verify`，检查是否有额外挂载覆盖 `/fonts`。
- 本机找不到 Quarto 或字体：确认 VS Code 已进入容器。Git worktree 的 `.git` 若指向宿主绝对路径，容器内源控可能不可用；完整源控建议普通 clone，专用 worktree 需自行挂载共享 Git 目录。
- 配置以固定镜像名启动，当前 macOS 不生成 `vsc-…` 标签；Linux UID 匹配或新增 Features 可能产生派生镜像。`initializeCommand` 每次检查构建缓存；完全重装须手动执行 `docker build --no-cache -f .docker/Dockerfile -t zufe-quarto:local .` 后重建容器。
- 归档排版基线时保留源码、镜像标识、镜像内 `/opt/zufe/runtime.json` 和 `/fonts/manifest.json`。可设 `ZUFE_FONT_MANIFEST_SHA256` 在启动时核对清单；检查不安装字体。

对应上游 [ZUFE-Thesis v2.0.2](https://github.com/sqsssq/ZUFE-Thesis/tree/02095c182db4d356538eb7ac5dad36e133b4ce89)，提交 `02095c182db4d356538eb7ac5dad36e133b4ce89`。Docker 固定环境，字体角色仍由扩展绑定；模板或内容不同不保证逐像素一致。开发检查见 [CONTRIBUTING](../CONTRIBUTING.md)。
