# Docker 使用

首次构建需联网，镜像包含 Quarto 1.10.18、内置 Typst 0.15.1 和排版字体。写作时可直接[重新导出](#22-日常导出)，无需重建。

> [!CAUTION]
> 请勿分享含指定字体的本地镜像、归档和构建缓存。使用前请确认[字体授权](dependency.md#二字体与许可)。

## 一、VS Code 预览

1. 启动 [Docker Desktop](https://www.docker.com/products/docker-desktop/)，在 VS Code 安装 [Dev Containers](https://marketplace.visualstudio.com/items?itemName=ms-vscode-remote.remote-containers)。
2. 打开解压后的模板根目录，确认有 `index.qmd`、`.devcontainer/` 和 `.docker/`。执行 **Dev Containers: Reopen in Container**。如提示脚本无执行权限，按[首次构建](#21-首次构建)处理后重试。
3. 在容器终端运行 `quarto run preview/live.ts`，或选择「运行任务 → ZUFE: 实时预览」。打开终端中的完整链接，保存 QMD 后[网页预览](writing.md#13-保存后预览)自动更新。另开终端运行 `quarto render index.qmd` 生成正式 PDF。

再次打开容器时，脚本会离线校验镜像架构和构建文件，匹配即可复用。只需导出文件可以直接用[命令行](#二命令行)。

## 二、命令行

### 2.1 首次构建

启动 Docker，在模板根目录运行以下命令，生成 `_output/index.pdf`。Linux 也可使用 Docker Engine 和 [Compose 插件](https://docs.docker.com/compose/install/linux/)。

```sh
./.docker/build.cmd --render
```

- **仅构建**可运行 `./.docker/build.cmd`，无需 Compose。
- **启动失败**时，先用 `docker version` 检查 Server，再用 `docker compose version` 检查插件。
- **脚本无执行权限**时，macOS 或 Linux 可运行 `chmod u+x .docker/build.cmd` 后重试，或直接运行 `sh .docker/build.sh --render`。Windows 使用 `.\.docker\build.cmd --render`。
- **原生 Linux 写入失败**时，若论文目录归当前用户所有，在同一终端运行 `export ZUFE_USER="$(id -u):$(id -g)"` 后重试。

### 2.2 日常导出

```sh
# PDF
docker compose -f .docker/compose.yaml run --rm render

# Word
docker compose -f .docker/compose.yaml run --rm render quarto render index.qmd --to zufe-thesis-docx
```

结果保存在 `_output/`。在开发容器内可直接运行 `quarto render index.qmd` 或 `quarto render index.qmd --to zufe-thesis-docx`。用桌面 Word 打开文档仍需[本机字体](docx.md#二环境要求)。

### 2.3 挂载其他写作目录

设置 `ZUFE_PROJECT_DIR` 指向另一份完整项目，例如 `export ZUFE_PROJECT_DIR="/home/lin/毕业论文 初稿"`，再执行导出命令。推荐绝对路径，相对路径以 `.docker/compose.yaml` 所在目录为准。

用 `docker compose -f .docker/compose.yaml config` 检查挂载到 `/work` 的目录。可用 `ZUFE_QUARTO_IMAGE` 指定命令行使用的镜像。

## 三、离线渲染

首次构建完成后，可在系统终端断网生成 PDF。若只建过开发容器，将命令末尾的 `zufe-quarto:local` 换成 `zufe-quarto:editor`。

```sh
docker run --rm --init --pull never --network none --mount "type=bind,source=$PWD,target=/work" zufe-quarto:local
```

原生 Linux 如需指定文件所有者，在 `docker run` 后加 `--user "$(id -u):$(id -g)"`。`ZUFE_USER` 只对 Compose 生效。

## 四、镜像与选源

首次构建从 Debian、GitHub 获取基础环境并[下载字体](dependency.md#二字体与许可)。命令行使用 `zufe-quarto:local`，VS Code 使用 `zufe-quarto:editor`，后者多装 Git 和进程工具。版式随项目挂载，预览和导出都从本地读取。日常写作无需下载测试依赖。

固定公共基础镜像摘要的版本才会自动选源。脚本优先复用平台和摘要匹配的本地镜像，否则按 GHCR → 南大 → DaoCloud 的顺序尝试同一摘要。每站 6 秒的限制只用于连接探测。可用 `ZUFE_BASE_REGISTRY` 指定 `ghcr.io`、`ghcr.nju.edu.cn` 或 `m.daocloud.io/ghcr.io`。

## 五、切换到 Docker 后仍在用旧字体

容器挂载整个论文目录，扩展内的自备字体优先于镜像字体。若看到 `[ZUFE-FONTS]`，先备份，再核对[项目字体目录](dependency.md#22-本机字体)。入口文件旁旧版生成的 `zufe-quarto-assets/fonts/` 不再加载。可在全新解压的模板中对照镜像字体的效果。
