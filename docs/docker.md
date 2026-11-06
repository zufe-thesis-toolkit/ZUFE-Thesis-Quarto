# Docker 环境与上游复用

项目使用 Linux 双镜像，宿主机只需 Docker、BuildKit 和 Compose 2.22 或更新版本。Docker 固定工具环境，正文与标题等字体角色仍由模板和扩展显式绑定。

| 对象 | 职责 |
| --- | --- |
| `zufe-tex:local`／服务 `tex` | XeLaTeX、Biber、latexmk、上游宏包、字体准备与 PDF 检查工具 |
| `zufe-quarto:local`／服务 `render` | 继承 TeX 层，加入 Quarto 与验证依赖 |
| `zufe-fonts` 数据卷 | 运行时取得的字体及来源清单；不进入镜像 |

Compose 的 `additional_contexts: service:tex` 将实际构建的 TeX 结果提供给 Quarto 的 `FROM`，遵循 [Docker 官方用法](https://docs.docker.com/compose/how-tos/dependent-images/)。当前镜像在本机构建，未发布公共镜像。

## 构建与运行

在仓库根目录的 macOS、Linux 或 WSL 终端执行：

```sh
docker compose -f .docker/compose.yaml run --build --rm --user "$(id -u):$(id -g)" render
```

首次构建并准备字体，日常渲染去掉 `--build`。`tex` 服务核验成功后才启动 `render`；后者将项目挂载到 `/work`，只读挂载 `/fonts`，在关闭网络的容器中生成 `_output/index.pdf`。其他入口可在服务名后追加 `quarto render other.qmd --to zufe-thesis-pdf`。字体来源、缓存核验与许可说明见[字体文档](font.md)。

`ZUFE_PROJECT_DIR` 可指定写作目录，`ZUFE_FONT_VOLUME` 可指定字体卷，`ZUFE_TEX_IMAGE`、`ZUFE_QUARTO_IMAGE` 可指定已有本地镜像。`run --rm` 删除本次渲染容器；清理已停止的准备容器和网络时执行：

```sh
docker compose -f .docker/compose.yaml down
```

镜像与字体卷仍保留；附加 `--volumes` 会删除字体缓存。

Dockerfile 固定 Debian 基础摘要、软件包快照和 Quarto／uv 下载哈希。归档论文时保留源文件、两个镜像的 `docker image inspect` 结果、镜像内 `/opt/zufe/tex-build.json` 与 `/opt/zufe/quarto-build.json`，以及字体清单。构建记录可用 `docker run --rm <镜像> cat <路径>` 读取。修改基础层后应重建 Quarto 层并检查实际 PDF。

## 编译上游 LaTeX 模板

本项目对应上游 [sqsssq/ZUFE-Thesis v2.0.2](https://github.com/sqsssq/ZUFE-Thesis/tree/02095c182db4d356538eb7ac5dad36e133b4ce89)，基线提交 **`02095c182db4d356538eb7ac5dad36e133b4ce89`**。入口为 `main.tex`，`latexmkrc` 调用 XeLaTeX 和 Biber。

上游可独立使用 TeX 层，无需 Quarto 或 Compose。在本仓库构建：

```sh
docker build -f .docker/tex/Dockerfile -t zufe-tex:local .
```

然后进入上游工程，准备字体并离线编译：

```sh
cd /absolute/path/to/ZUFE-Thesis
docker run --rm --init --mount type=volume,source=zufe-fonts,target=/fonts \
  zufe-tex:local zufe-fonts bootstrap
docker run --rm --init --network none --user "$(id -u):$(id -g)" \
  --mount type=volume,source=zufe-fonts,target=/fonts,readonly \
  --mount "type=bind,source=$PWD,target=/work" \
  zufe-tex:local
```

默认执行 `latexmk -pdfxe main.tex`，含遇错中止选项，输出 `main.pdf`。向上游移植构建配置时，须一并提供 Dockerfile 引用的共享文件。

### 对齐上游字体角色

上游 `v2.0.2` 保留 CTeX 的中文无衬线和等宽默认角色，在 Linux 中可能使用 FandolHei、FandolFang；安装指定字体本身不会改写这些角色。项目的[两角色补丁](../.docker/tex/upstream-font-roles.patch)显式指定 `SimHei`、`FangSong`，并采用与 Quarto 相同的合成粗体／斜体选项。在上游目录应用：

```sh
git apply --check /absolute/path/to/ZUFE-Thesis-Quarto/.docker/tex/upstream-font-roles.patch
git apply /absolute/path/to/ZUFE-Thesis-Quarto/.docker/tex/upstream-font-roles.patch
```

补丁仅对齐这两个字体角色，不改正文或其他版式。重新编译时可在镜像名后追加 `latexmk -gg -pdfxe main.tex`；最终效果仍须结合相同内容、字体文件和实际 PDF 检查。
