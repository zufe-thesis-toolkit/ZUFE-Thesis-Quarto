# Docker 环境与上游复用

项目使用 Linux 双镜像：TeX 层可独立供上游使用，Quarto 层继承同一环境。原版字体在运行时下载到私有卷，编译阶段关闭网络；宿主机无需安装 Quarto、TeX 或字体。

| 对象 | 职责 |
| --- | --- |
| `zufe-tex:local`／Compose 服务 `tex` | XeLaTeX、Biber、latexmk、上游宏包、TeX 字体、字体准备与 PDF 检查工具 |
| `zufe-quarto:local`／Compose 服务 `render` | 在 TeX 层之上加入 Quarto 与验证依赖 |
| `zufe-fonts` 数据卷 | 自动取得的九个指定字形、文件哈希与来源清单 |

镜像不包含论文内容或上述私有字体，目前在本机构建，未发布公共镜像。字体来源与许可边界见[字体许可说明](font-licensing-review.md)。

## 构建与日常使用

需要可运行 Linux 容器的 Docker、BuildKit 与 Compose 2.22 或更新版本。以下命令在仓库根目录的 macOS、Linux 或 WSL 终端执行。首次构建、准备字体并生成 PDF：

```sh
docker compose -f .docker/compose.yaml run --build --rm --user "$(id -u):$(id -g)" render
```

日常修改论文后去掉 `--build`：

```sh
docker compose -f .docker/compose.yaml run --rm --user "$(id -u):$(id -g)" render
```

`tex` 服务先核验或准备字体，成功后才启动 `render`。后者以当前用户身份挂载项目到 `/work`，只读挂载字体到 `/fonts`，在关闭网络的容器中渲染 `index.qmd`；输出保存在项目的 `_output/`。其他入口或参数写成 `render quarto render other.qmd --to zufe-thesis-pdf`。

首次字体下载合计 60,061,768 字节，约 60.1 MB：四个中文字体直接来自微软字体服务，隶书沿用项目既有仓库，Times 来自小型 corefonts 包。无需下载 Windows ISO 或补充字体介质。URL、大小和 SHA-256 由[来源清单](../.docker/fonts/sources.json)固定；完整缓存会复用，不自动替换。

只构建工具镜像、单独准备字体或核验缓存：

```sh
docker compose -f .docker/compose.yaml build
docker compose -f .docker/compose.yaml run --rm tex zufe-fonts bootstrap
docker compose -f .docker/compose.yaml run --rm tex zufe-fonts verify
```

Compose 通过 `additional_contexts: service:tex` 把实际构建的 TeX 结果提供给 Quarto 的 `FROM`，不需要先发布基础镜像，也不要求特定的 Docker 镜像存储后端。其依赖声明遵循 [Docker 官方用法](https://docs.docker.com/compose/how-tos/dependent-images/)。Quarto／uv 下载位于独立构建阶段，后续修改字体工具可复用下载缓存。

## 缓存与环境记录

字体卷独立于项目和镜像。重新克隆或重建不会删除它；完整缓存核验通过后无需联网下载。`ZUFE_FONT_VOLUME` 可设置另一卷名，`ZUFE_PROJECT_DIR` 可指定另一个写作目录，`ZUFE_TEX_IMAGE` 与 `ZUFE_QUARTO_IMAGE` 可改用已有本地镜像标签。需要固定实际字体集合时，保存 `verify` 输出中的清单哈希，再设置 `ZUFE_FONT_MANIFEST_SHA256`。

`run --rm` 自动删除渲染容器；已停止的字体准备容器和 Compose 网络可用下面的命令清理，镜像及字体卷仍保留：

```sh
docker compose -f .docker/compose.yaml down
```

不要附加 `--volumes`，除非确实要删除字体缓存。

Dockerfile 固定 Debian 基础摘要、软件包快照和 Quarto／uv 下载哈希；TeX Live 与 Biber 来自同一快照。归档论文时，保存源文件、`docker image inspect zufe-tex:local zufe-quarto:local` 的镜像标识，以及镜像内 `/opt/zufe/tex-build.json`、`/opt/zufe/quarto-build.json` 和字体核验结果。构建记录可用 `docker run --rm <镜像> cat <路径>` 读取。它们用于识别实际环境，不替代镜像和字体缓存备份。

修改基础层后重新构建 Quarto 层，并渲染代表性论文。Git 忽略规则、字体角色清单、来源记录、许可证和依赖锁仍用于防止误分发、定位排版基线及复现检查。

## 编译上游 LaTeX 模板

上游基线记录在 [`upstream.json`](../_extensions/zufe-thesis/upstream.json)：`sqsssq/ZUFE-Thesis` 的 `v2.0.2`，提交 `02095c182db4d356538eb7ac5dad36e133b4ce89`。入口 `main.tex` 的 `latexmkrc` 调用 XeLaTeX 和 Biber。

上游只需要 TeX 基础镜像，无需 Quarto 或 Compose。在本仓库构建：

```sh
docker build -f .docker/tex/Dockerfile -t zufe-tex:local .
```

然后在上游工程目录准备字体并离线编译：

```sh
cd /absolute/path/to/ZUFE-Thesis
docker run --rm --init --mount type=volume,source=zufe-fonts,target=/fonts \
  zufe-tex:local zufe-fonts bootstrap
docker run --rm --init --network none --user "$(id -u):$(id -g)" \
  --mount type=volume,source=zufe-fonts,target=/fonts,readonly \
  --mount "type=bind,source=$PWD,target=/work" \
  zufe-tex:local
```

默认命令为 `latexmk -pdfxe main.tex`，含遇错中止选项，输出为上游目录中的 `main.pdf`。基础镜像的 Fontconfig 可通过 `SimSun`、`Times New Roman` 等名称发现私有卷字体。若需向上游移植构建配置，须一并提供 Dockerfile 引用的共享文件；无需引入 Quarto 层或下游论文内容。

### 对齐上游的中文字体角色

上游 `v2.0.2` 重设中文正文和命名字族，却保留 CTeX 的无衬线、等宽角色默认值。在 Linux 中，这两个角色可能分别使用 FandolHei、FandolFang；范文 `test.py` 的中文字符串会触发后者。

本项目提供[两角色补丁](../.docker/tex/upstream-font-roles.patch)，显式指定中文无衬线 `SimHei` 和等宽 `FangSong`，采用与 Quarto 相同的合成粗体／斜体选项。在上游目录审阅并应用：

```sh
git apply --check /absolute/path/to/ZUFE-Thesis-Quarto/.docker/tex/upstream-font-roles.patch
git apply /absolute/path/to/ZUFE-Thesis-Quarto/.docker/tex/upstream-font-roles.patch
```

再用前述离线容器重新编译；需要清理旧产物时，在镜像名后追加 `latexmk -gg -pdfxe main.tex`。补丁要求指定字体存在，不改变论文正文，也未擅自修改上游仓库。

### 已完成验证的范围

此前固定字体缓存已在本机 ARM64 和 Docker Desktop 模拟的 AMD64 下完成双镜像构建、契约检查及断网渲染；13 页默认论文的文字坐标和 96 dpi 页面图像一致。该结果不代表原生 x86 宿主机或远端 CI 已通过。

两角色补丁与 Quarto 绑定的同内容对照覆盖 21 组字体度量及 Python listings：度量与 110 dpi 图像一致，九个指定字形全部嵌入。17 页上游范文应用补丁后，文字及坐标不变，仅第 10 页中文代码由 FandolFang 改为 FangSong，已目视检查。

新直链方案已在 ARM64 Linux 容器中从空字体卷实际下载全部九个字形并渲染。13 页 Quarto 论文、17 页已对齐字体角色的上游范文和九字形对照页，与此前缓存的全部文字坐标及逐页 96 dpi 图像一致；对照页的 21 组字体度量一致，所有字体均嵌入。该结果针对这些样本，不代表所有输入内容或原生 AMD64 均已测试。

宋体 5.23 与此前 5.21 的 28,806 个共有 Unicode 字符逐字轮廓及水平、垂直度量相同，并新增 43 个字符；黑体、楷体、仿宋的渲染相关表和字符映射与此前文件相同。文件版本和哈希并非全部相同，复现旧成果时仍应保留旧缓存。
