# Docker 使用

Docker 自动拉取固定摘要的公共基础镜像（Quarto、TeX、宏包与检查依赖），再在本机下载并安装指定字体，得到 `zufe-quarto:local`，无需字体卷或宿主机字体。首次需要联网，之后复用已有镜像层。

> [!CAUTION]
> **本地镜像 `zufe-quarto:local`、其归档及导出的构建缓存含字体，不得发布或分享。** 公共基础镜像不含这些指定字体。字体自动安装仅供个人学习环境配置，不替代授权；日常写作强烈建议采用本机方案，手动配置具有相应使用授权的字体。来源与许可见[依赖说明](dependency.md#二字体与许可)。

## 一、VS Code 预览

1. 安装并启动 [Docker Desktop](https://www.docker.com/products/docker-desktop/)，在 VS Code 安装 [Dev Containers](https://marketplace.visualstudio.com/items?itemName=ms-vscode-remote.remote-containers)。Linux 也可使用 Docker Engine。
2. 解压 Release 的 `zufe-thesis.zip`，或获取完整仓库，打开含 `.devcontainer/` 和 `.docker/` 的目录。
3. 运行 `Dev Containers: Reopen in Container`，等待镜像构建与 `quarto.quarto` 扩展安装完成。
4. 打开 `index.qmd`，点击 **Preview**。侧边显示 PDF，文件同时生成在 `_output/index.pdf`。

日常修改论文无需重建。

## 二、命令行

在仓库根目录执行，日常可去掉 `--build`：

```sh
docker compose -f .docker/compose.yaml run --build --rm render
```

> `ZUFE_PROJECT_DIR` 指定写作目录，`ZUFE_QUARTO_IMAGE` 指定 CLI 镜像名。

其他入口可在服务名后追加 `quarto render other.qmd --to zufe-thesis-pdf`。容器终端可直接运行 `quarto render index.qmd`。

### 三、离线渲染

已有镜像可关闭网络渲染，远程字体来源不可用不影响它：

```sh
docker run --rm --init --network none \
  --mount "type=bind,source=$PWD,target=/work" zufe-quarto:local
```

开发检查见 [CONTRIBUTING](../CONTRIBUTING.md)。

## 四、基础镜像入口

默认从 GHCR 拉取，无需登录。`.docker/Dockerfile` 用于发布公共基础镜像。日常由 Dev Container 或 Compose 自动构建 `.docker/Dockerfile.local`，补装字体后启动容器。

备用入口为南大 `ghcr.nju.edu.cn`。需要切换时，将 `.docker/Dockerfile.local` 顶部的 `BASE_REGISTRY=ghcr.io` 改为 `BASE_REGISTRY=ghcr.nju.edu.cn`，再重新生成容器或执行上述 Compose 命令；镜像摘要保持不变。
