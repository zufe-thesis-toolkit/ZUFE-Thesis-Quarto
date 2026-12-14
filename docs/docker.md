# Docker 使用

首次构建需联网。镜像包含 Quarto、TeX、宏包和排版字体。修改论文后可直接[重新导出](#22-日常导出)，无需重建镜像。初次安装可参照[小白教程](https://quarto.glacia.fun/guide.html)。

> [!CAUTION]
> 请勿发布或分享含字体的本地镜像、归档和构建缓存。自动安装不能替代[字体授权](dependency.md#二字体与许可)。

## 一、VS Code 预览

> [!NOTE]
> 实时预览可选。只需导出文件时，启动 Docker，解压模板，直接使用[命令行](#二命令行)。

1. 启动 [Docker Desktop](https://www.docker.com/products/docker-desktop/)，在 VS Code 安装 [Dev Containers](https://marketplace.visualstudio.com/items?itemName=ms-vscode-remote.remote-containers)。Linux 也可使用 Docker Engine 和 `curl`。使用 `--render` 或日常 Compose 命令时还需 [Compose 插件](https://docs.docker.com/compose/install/linux/)。
2. 解压 [`zufe-thesis.zip`](https://github.com/zufe-thesis-toolkit/ZUFE-Thesis-Quarto/releases/latest/download/zufe-thesis.zip) 或克隆仓库。在 VS Code 打开含 `index.qmd`、`.devcontainer/` 和 `.docker/` 的目录。
3. 执行 `Dev Containers: Reopen in Container`，等待镜像构建和 `quarto.quarto` 扩展安装完成。
4. 打开 `index.qmd`，点击 **Preview**。侧边显示 PDF，文件保存在 `_output/index.pdf`。

重新打开时，启动脚本先离线核对完整镜像的架构、基础镜像摘要和构建文件。匹配后直接复用，即使基础镜像已清理也能启动。旧镜像缺少校验清单或构建配置已变化时，需要重新构建。首次安装 VS Code 扩展仍需联网。

## 二、命令行

### 2.1 首次构建

在系统终端进入解压后的项目根目录。以下命令先检查 Docker 引擎和 Compose，再自动选择镜像源、构建本地镜像并生成 `_output/index.pdf`。

```sh
./.docker/build.cmd --render
```

启动失败时，用 `docker version` 确认能看到 Server 信息，再用 `docker compose version` 检查插件。只构建镜像可运行 `./.docker/build.cmd`，无需 Compose。

若 macOS 或 Linux 解压后运行 `./.docker/build.cmd` 就提示 `Permission denied`，可按以下步骤处理。Windows 仍使用 `.\.docker\build.cmd --render`。

1. 在项目根目录运行 `ls -l .docker/build.cmd`。若当前用户缺少执行权限，运行 `chmod u+x .docker/build.cmd`。
2. 重试命令或重新打开开发容器。只需在终端导出时，也可运行 `sh .docker/build.sh --render`。若磁盘禁止执行脚本，请将项目移到允许执行的目录。

> [!TIP]
> 原生 Linux 上，若论文目录归当前用户所有，但创建 `/work/.quarto` 或写入 `_output/` 时提示 `Permission denied`，请在同一终端运行 `export ZUFE_USER="$(id -u):$(id -g)"` 后重试。Compose 将以你的用户和组编号导出文件。

### 2.2 日常导出

在系统终端按目标格式选择一条命令。

```sh
# PDF
docker compose -f .docker/compose.yaml run --rm render

# Word
docker compose -f .docker/compose.yaml run --rm render quarto render index.qmd --to zufe-thesis-docx
```

渲染其他文件时，在 `render` 服务名后追加命令，如 `quarto render other.qmd --to zufe-thesis-pdf`。可用 `ZUFE_QUARTO_IMAGE` 指定命令行使用的镜像。

> [!TIP]
> 已进入开发容器时，可直接运行 `quarto render index.qmd` 或 `quarto render index.qmd --to zufe-thesis-docx`。打开 `_output/index.docx` 时，桌面 Word 仍需[本机字体](docx.md#二环境要求)。

### 2.3 挂载其他写作目录

在当前项目写作时，无需设置 `ZUFE_PROJECT_DIR`。如需挂载其他项目，请用绝对路径指定包含 `index.qmd` 的目录。例如在 Linux 终端运行 `export ZUFE_PROJECT_DIR="/home/lin/毕业论文 初稿"`，再执行导出命令。

相对路径以 `.docker/compose.yaml` 所在目录为准。`.` 指向 `.docker/`，默认值 `..` 才指向项目根目录。可运行 `docker compose -f .docker/compose.yaml config`，在 `volumes` 中确认挂载到 `/work` 的 `source`。此命令只显示配置，不会导出文件。

## 三、离线渲染

本地镜像建好后，在项目根目录运行以下命令即可断网生成 PDF。

```sh
docker run --rm --init --pull never --network none --mount "type=bind,source=$PWD,target=/work" zufe-quarto:local
```

原生 Linux 如需指定文件所有者，在上面的 `docker run` 后加 `--user "$(id -u):$(id -g)"`。`ZUFE_USER` 只对 Compose 生效。

## 四、镜像与选源

| 镜像 | 用途 |
| --- | --- |
| `ghcr.io/zufe-thesis-toolkit/zufe-quarto-base` | 公共基础镜像，由 `.docker/Dockerfile` 构建，含工具与检查依赖，不含指定字体 |
| `zufe-quarto-base:local` | 固定摘要的基础镜像在本机的标签 |
| `zufe-quarto:local` | `.docker/Dockerfile.local` 补装字体后生成的本地镜像 |

启动脚本优先复用平台和摘要匹配的基础镜像，否则依次探测 **GHCR → 南大 → DaoCloud**，无需登录。各来源使用相同摘要。

每站的 **6 秒** 超时仅限终端的连接探测。探测成功后，Docker 才会请求指定版本、下载镜像层，这一步可能需要几分钟。自动模式下探测或拉取失败会换源。

如果 Docker 使用了单独的代理，终端探测可能失败。可在构建前设置 `ZUFE_BASE_REGISTRY`，值为 `ghcr.io`、`ghcr.nju.edu.cn` 或 `m.daocloud.io/ghcr.io` 之一。指定后只用该站，即使探测失败也会让 Docker 尝试拉取一次。取消该变量即可恢复自动选源。

安装字体使用[独立的下载地址](dependency.md#二字体与许可)。此时请按报错中的文件名和来源排查。开发验收见[贡献指南](../.github/CONTRIBUTING.md#三验证改动)。

## 五、切换到 Docker 后仍在用旧字体

Docker 会挂载整个论文目录。生成 PDF 时，模板优先使用项目字体，缺项才查找容器内的字体。重建镜像不会清除项目里的旧文件。

看到 `[ZUFE-FONTS]` 时，请区分两处目录。

| 位置 | 用途 |
| --- | --- |
| `_extensions/zufe-thesis/pdf/zufe-quarto-assets/fonts/` | 自行放入的字体原件。`_extensions/` 下可能多一层作者目录 |
| 入口文件旁的 `zufe-quarto-assets/fonts/` | Quarto 生成的副本。移走原件后，旧副本仍可能生效 |

提示只列出渲染前仅存在于生成目录、或与原件内容不同的文件。若希望完全使用镜像字体，先在全新解压的模板中验证，再备份并移出两处目录中自行添加的字体及其副本。若要保留自备字体，请保留原件，备份并移出有疑问的副本后重新导出。
