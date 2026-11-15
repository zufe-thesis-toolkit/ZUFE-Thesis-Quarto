# Docker 使用

Docker 自动拉取固定摘要的公共基础镜像 `zufe-quarto-base`（Quarto、TeX、宏包与检查依赖），在本地标记为 `zufe-quarto-base:local`，再下载并安装指定字体，得到 `zufe-quarto:local`，无需字体卷或宿主机字体。首次需要联网，之后复用已有镜像层。

> [!CAUTION]
> **本地镜像 `zufe-quarto:local`、其归档及构建缓存含字体，不得发布或分享。** 公共基础镜像不含指定字体。自动安装不替代字体授权，来源与许可见[依赖说明](dependency.md#二字体与许可)。

## 一、VS Code 预览

1. 安装并启动 [Docker Desktop](https://www.docker.com/products/docker-desktop/)，在 VS Code 安装 [Dev Containers](https://marketplace.visualstudio.com/items?itemName=ms-vscode-remote.remote-containers)。Linux 也可使用 Docker Engine，另需 `curl`。
2. 解压 Release 的 `zufe-thesis.zip`，或获取完整仓库，打开含 `.devcontainer/` 和 `.docker/` 的目录。
3. 运行 `Dev Containers: Reopen in Container`，等待镜像构建与 `quarto.quarto` 扩展安装完成。
4. 打开 `index.qmd`，点击 **Preview**。侧边显示 PDF，文件同时生成在 `_output/index.pdf`。

日常修改论文无需重建。

## 二、命令行

在仓库根目录执行，自动选源、构建并渲染：

```sh
./.docker/build.cmd --render
```

> `ZUFE_PROJECT_DIR` 指定写作目录，`ZUFE_QUARTO_IMAGE` 指定 CLI 镜像名。

日常可直接运行 `docker compose -f .docker/compose.yaml run --rm render`；渲染其他文件时，在该命令后追加 `quarto render other.qmd --to zufe-thesis-pdf`。容器终端可直接运行 `quarto render index.qmd`。

导出 Word：

```sh
docker compose -f .docker/compose.yaml run --rm render \
  quarto render index.qmd --to zufe-thesis-docx
```

输出 `_output/index.docx`。桌面 Word 仍需本机字体，见 [Word 导出](docx.md)。

## 三、离线渲染

已有镜像可关闭网络渲染，远程字体来源不可用不影响它：

```sh
docker run --rm --init --network none \
  --mount "type=bind,source=$PWD,target=/work" zufe-quarto:local
```

开发检查见 [CONTRIBUTING](../.github/CONTRIBUTING.md)。

## 四、基础镜像入口

镜像名称按用途区分，两个本地镜像均使用 `local` 标签：

| 用途 | 镜像名称 |
| --- | --- |
| 公共基础镜像 | `ghcr.io/seraphinaglacia/zufe-quarto-base`（按固定摘要拉取） |
| 本地基础镜像 | `zufe-quarto-base:local` |
| 安装字体后的本地镜像 | `zufe-quarto:local` |

从旧版升级时，先更新 `.docker/build.cmd` 与 `.docker/build.sh`。若本地仍有 `zufe-base:local`，且尚无 `zufe-quarto-base:local`，可迁移已有标签：

```sh
docker tag zufe-base:local zufe-quarto-base:local
docker image rm zufe-base:local
```

这只调整本地标签，不下载镜像或字体；启动脚本仍会核对固定摘要与平台。v2.0.0 ZIP 保留旧版脚本；v2.0.1 起的 Release ZIP 已使用新命名，旧项目也可单独更新上述两个文件。

`.docker/Dockerfile` 用于发布公共基础镜像；用户入口自动构建 `.docker/Dockerfile.local`，补装字体后启动容器。已有相同摘要和平台的本地基础镜像时直接复用，否则按 **GHCR → 南大 → DaoCloud** 顺序探测，无需登录。

每个连接探针最多等待 **6 秒**，完整镜像下载不受这个时限约束。探针失败或镜像拉取明确失败时尝试下一站；字体安装等构建错误直接报错。各入口使用同一固定摘要，选源不会更换字体或排版环境。
