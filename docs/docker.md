# Docker 使用

构建一个本地镜像 `zufe-quarto:local` 包含 Quarto、TeX、宏包、检查工具与指定字体，无需字体卷或宿主机字体。首次构建需要联网，未变化的构建层会复用。

> [!CAUTION]
> **镜像、镜像归档及导出的构建缓存含字体，仅供本地使用，不得发布或分享。** 来源与许可见[依赖说明](dependency.md#二字体与许可)。

## 一、VS Code 预览

1. 安装并启动 [Docker Desktop](https://www.docker.com/products/docker-desktop/)，在 VS Code 安装 [Dev Containers](https://marketplace.visualstudio.com/items?itemName=ms-vscode-remote.remote-containers)。Linux 也可使用 Docker Engine。
2. 获取包含 Docker 配置的完整仓库内容”，打开含 `.devcontainer/` 和 `.docker/` 的目录。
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
