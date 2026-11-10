# Docker 使用

Docker 自动拉取固定摘要的公共基础镜像（Quarto、TeX、宏包与检查依赖），再在本机下载并安装指定字体，得到 `zufe-quarto:local`，无需字体卷或宿主机字体。首次需要联网，之后复用已有镜像层。

> [!CAUTION]
> **本地镜像 `zufe-quarto:local`、其归档及导出的构建缓存含字体，不得发布或分享。** 公共基础镜像不含这些指定字体。字体自动安装仅供个人学习环境配置，不替代授权；日常写作强烈建议采用本机方案，手动配置具有相应使用授权的字体。来源与许可见[依赖说明](dependency.md#二字体与许可)。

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

Word 文件保存到宿主机的 `_output/index.docx`。镜像里的字体用于容器排版，不会安装到宿主机，也不会嵌入 DOCX；在 Word 中查看和编辑时仍需宿主机具备对应字体，见 [Word 导出说明](docx.md)。

### 三、离线渲染

已有镜像可关闭网络渲染，远程字体来源不可用不影响它：

```sh
docker run --rm --init --network none \
  --mount "type=bind,source=$PWD,target=/work" zufe-quarto:local
```

开发检查见 [CONTRIBUTING](../CONTRIBUTING.md)。

## 四、基础镜像入口

`.docker/Dockerfile` 用于发布公共基础镜像；用户入口自动构建 `.docker/Dockerfile.local`，补装字体后启动容器。已有相同摘要和平台的本地基础镜像时直接复用，否则按 **GHCR → 南大 → DaoCloud** 顺序探测，无需登录。

每个连接探针最多等待 **6 秒**，完整镜像下载不受这个时限约束。探针失败或镜像拉取明确失败时尝试下一站；字体安装等构建错误直接报错。各入口使用同一固定摘要，选源不会更换字体或排版环境。
