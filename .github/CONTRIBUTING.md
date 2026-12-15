# 贡献指南

参与项目请遵守[社区行为准则](CODE_OF_CONDUCT.md)。

## 一、反馈问题

先搜索[已有 Issue](https://github.com/zufe-thesis-toolkit/ZUFE-Thesis-Quarto/issues)。[新建 Issue](https://github.com/zufe-thesis-toolkit/ZUFE-Thesis-Quarto/issues/new) 时请提供以下信息。

- 系统、Quarto 与扩展版本、运行环境（本机或 Docker）、导出格式及 Word 版本（如适用）。
- 最小 QMD 示例、相关 YAML、执行命令和首条报错。
- 预期与实际结果。排版问题可附局部截图，注明稿件类型与页码。

> [!CAUTION]
> 用虚构信息替换姓名、学号和导师资料。请勿上传完整论文或评阅意见。

## 二、提交修改

### 2.1 准备环境

用 VS Code 打开完整仓库。排版预览可用[开发容器](../docs/docker.md#一vs-code-预览)，测试和打包使用[验收镜像](#31-自动检查)。发行包不含测试脚本。

| 路径 | 用途 |
| --- | --- |
| [`_extensions/zufe-thesis/`](../_extensions/zufe-thesis/) | `_extension.yml` 注册格式，`shared/` 存放共用规则，`pdf/` 与 `docx/` 分别负责排版和转换 |
| [`docs/`](../docs/) · [`article/`](../article/) | 使用指南与示例章节 |
| [`scripts/`](../scripts/) · [`tests/`](../tests/) | 打包、检查与验收样例 |

共用版式在 [ZUFE-Thesis-Typst](https://github.com/zufe-thesis-toolkit/ZUFE-Thesis-Typst) 修复，随正式版[自动同步](#44-同步-typst-版式)。QMD 转换、预览和 Word 逻辑留在本仓库。

### 2.2 提交 Pull Request

1. 从 `main` 新建分支，每次聚焦一个问题。
2. 按[第三节](#三验证改动)验证改动。仅改文档时，核对标题编号、链接、命令和示例。
3. 在 PR 中说明原因、关联问题、验证结果和未测范围。版式改动请附前后对照。

## 三、验证改动

### 3.1 自动检查

在宿主机终端进入仓库根目录。以下 Docker 命令均在此执行。运行单项测试时，把 `bash scripts/check.sh` 换成相应的测试命令。

```sh
docker build --target verify -f .docker/Dockerfile.local -t zufe-quarto:verify .
docker run --init --rm --network none -v "$PWD:/work" zufe-quarto:verify bash scripts/check.sh
```

快速检查可在末尾加 `--contracts`。报告位于 `.work/checks/run.*/artifacts/`。单项命令、长文种子与预期结果见[测试说明](../tests/README.md)。

### 3.2 排版与样式

| 改动 | 验收方法 |
| --- | --- |
| 标题、图表题、页序、间距 | 五类稿件对照基准 PDF 和 Word 打印页。同步版式时另用同一份 Typst 输入分别加载上游和内置版式，逐页对照 |
| 封面 | 类别标题按纸面居中。硕博封面六行标签左侧对齐，下划线两端对齐，主副标题逐行按填写栏中线居中 |
| 评阅表 | 五类表格分别对照[原稿](../tests/fixtures/review-forms/)，确认 Word 表格可编辑。原稿不随包分发 |
| Word 样式 | 运行 `python3 scripts/build-docx-reference.py`，提交生成的 `_extensions/zufe-thesis/docx/reference.docx` |

> [!IMPORTANT]
> XML 检查无法验证实际分页。用 Word 打开样稿，分页后更新整个目录。对照 PDF 检查字体、间距、公式和图表分页，按学位和平台记录目视结果。

<details>
<summary>评阅表源码与 Word 测试样例</summary>

- [PDF 评阅表](../_extensions/zufe-thesis/pdf/zufe-typst/src/pages/review.typ)负责五类稿件的版式及预填。
- 用[公式样例](../tests/fixtures/docx-math.qmd)和[分页样例](../tests/fixtures/docx-pagination.qmd)检查 Word 导出。分页样例中的 `figure.png` 取自[校徽原图](../_extensions/zufe-thesis/pdf/zufe-quarto-assets/InitFile/schoolLogo.png)。

</details>

## 四、维护与发布

<details>
<summary>架构复测、发行附件、基础镜像与版式同步</summary>

### 4.1 架构与环境复测

目录、渲染链、依赖或 Docker 有重大调整时，先提交留档，再复测。

1. 停止本项目的 Compose 服务和开发容器。用临时 builder 和新镜像名，按固定摘要无缓存重建 `.docker/Dockerfile.local`（`docker buildx build --pull --no-cache --load`）。
2. 用 `verify` 镜像断网运行 `bash scripts/check.sh`。解压新 ZIP，执行 `./.docker/build.cmd`，验证 `quarto use template`、`quarto add` 和 Compose 的 PDF、Word 导出。
3. 对照字体、分页、目录与间距，记录平台和差异。改动目录时另查文档链接、CI 路径、ZIP 内容与排除规则。
4. 保留报告，仅清理本次创建的临时容器、镜像和 builder。

### 4.2 发行包与附件

发布前手动运行[完整 CI](workflows/verify.yml)（`full: true`）。普通 PR 检查未覆盖完整 PDF 验收。本地打包时指定尚不存在的目录，生成 `.work/release/zufe-thesis.zip`。

```sh
docker run --rm --network none -v "$PWD:/work" zufe-quarto:verify python3 scripts/verify.py --package-only --work-dir .work/release
```

附件须来自同一提交。`<版本>` 含前缀 `v`，如 `v3.0.0`。

| 附件 | 验收要求 |
| --- | --- |
| `zufe-thesis.zip` | 验证安装与渲染，不可用 GitHub 源码包代替 |
| `zufe-thesis-example-<版本>.pdf` | 从安装包渲染并目视检查 |
| `zufe-thesis-example-<版本>.docx` | 同一示例，完成分页、目录更新与目视检查 |
| `zufe-thesis-examples-<版本>.zip` | 五类范文各含 PDF 和 Word，更新 Word 目录与页码 |
| `validation-<版本>.zip` | 验收摘要、环境版本、必要日志、PDF 与 Word 目视结果及未测范围 |
| `SHA256SUMS.txt` | 其余全部最终附件的 SHA-256 校验值 |

CI 上传检查报告。维护者整理附件，定稿后生成校验清单，上传后下载复核。

> [!CAUTION]
> 私有字体及缓存不得提交或打包。含字体的本地镜像和构建缓存不得发布。

### 4.3 基础镜像

依赖变化时，在装有 `uv` 的本机更新 `scripts/verify.py.lock`，再同步验收镜像依赖。

```sh
uv export --offline --script scripts/verify.py --locked --format requirements.txt --no-header --no-annotate > .docker/requirements.txt
```

推送 `docker-base-*` 标签触发[镜像发布](workflows/base-image.yml)。确认 `ghcr.io/zufe-thesis-toolkit/zufe-quarto-base` 的 amd64 和 arm64 版本均可匿名拉取后，在 `.docker/Dockerfile.local` 将 `ARG BASE_IMAGE=base` 替换为带 `ghcr.io/` 前缀和 `@sha256:…` 的完整镜像引用。

字体来源变化时复测首次构建和[离线渲染](../docs/docker.md#三离线渲染)。仅改本地镜像标签时，同步两平台启动脚本、测试和文档即可。论文、文档或本地标签改动无需重发基础镜像或更改摘要。

### 4.4 同步 Typst 版式

[Sync Typst layout](workflows/sync-typst.yml) 每天北京时间 06:23 检查上游最新正式版，也可在默认分支手动运行。发现新版后核验附件、许可和校徽，应用[三项适配](../_extensions/zufe-thesis/pdf/zufe-typst/SOURCES.md)，通过离线验收后创建 PR。同一版本只提一次，合并和发布由维护者决定。

- **首次启用**　在 Quarto 仓库的 Actions 设置中允许创建 PR。上游为私有时，添加 Actions 密钥 `TYPST_READ_TOKEN`，只授予上游仓库 `Contents: Read`。
- **本地核对**　运行 `python3 scripts/sync-typst.py --check /path/to/zufe-thesis-typst.zip`，断网核对已记录的发布包。省略 `--check` 和路径可用已登录的 `gh` 导入最新正式版。
- **同步中止**　检查文件清单、校徽、许可和[适配规则](../scripts/sync-typst.py)。同标签的提交或附件摘要发生变化时，先向上游核实。

</details>
