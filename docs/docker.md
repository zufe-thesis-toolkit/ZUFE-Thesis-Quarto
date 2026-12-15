# Docker 使用

## 一、VS Code 预览

1. 启动 [Docker Desktop](https://www.docker.com/products/docker-desktop/)，在 VS Code 安装 [Dev Containers](https://marketplace.visualstudio.com/items?itemName=ms-vscode-remote.remote-containers)。
2. 解压模板，用 VS Code 打开含 `index.qmd` 的文件夹。按 F1，执行 **Dev Containers: Reopen in Container**。首次构建需联网。
3. 打开任一章节或 `index.qmd`，点击右上角的 **Preview**，右侧自动打开 PDF。保存后预览自动刷新。

在容器终端运行 `quarto render index.qmd` 导出 PDF，或运行 `quarto render index.qmd --to zufe-thesis-docx` 导出 Word。文件保存在 `_output/`。

> [!CAUTION]
> 使用前请确认[字体授权](dependency.md#二字体与许可)。请勿分享含字体的本地镜像和构建缓存。

## 二、命令行

### 2.1 首次构建

在系统终端进入解压后的模板目录，启动 Docker，运行以下命令生成 `_output/index.pdf`。只构建环境时去掉 `--render`。

```sh
./.docker/build.cmd --render
```

- macOS 或 Linux 解压后若提示无执行权限，运行 `chmod u+x .docker/build.cmd preview/bin/quarto preview/bin/tools/pandoc`，再重试构建或重开容器。Windows 可用 `.\.docker\build.cmd --render`。
- 启动失败时，用 `docker version` 检查服务是否运行，用 `docker compose version` 检查 [Compose](https://docs.docker.com/compose/install/linux/)。

### 2.2 日常导出

在系统终端按需运行一条命令，无需重建。

```sh
# PDF
docker compose -f .docker/compose.yaml run --rm render

# Word
docker compose -f .docker/compose.yaml run --rm render quarto render index.qmd --to zufe-thesis-docx
```

Linux 用户对自己的论文目录没有写入权限时，在同一终端运行 `export ZUFE_USER="$(id -u):$(id -g)"` 后重试。

## 三、离线渲染

首次构建后，断网也可以导出 PDF。只建过开发容器时，改用 `zufe-quarto:editor`。

```sh
docker run --rm --init --pull never --network none --mount "type=bind,source=$PWD,target=/work" zufe-quarto:local
```

## 四、字体问题

下载失败时，核对[字体来源](../.docker/fonts/sources.json)能否访问。若提示 `Cannot write`，检查磁盘空间和目录权限。遇到 `[ZUFE-FONTS]` 时，先备份项目字体，再用新解压的模板对照。
