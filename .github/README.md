<div align="center">
  <img src="../_extensions/zufe-thesis/pdf/zufe-quarto-assets/InitFile/schoolLogo.png" width="128" alt="浙江财经大学校徽" />
  <br />
  <img src="https://quarto.org/assets/images/quarto.png" height="32" alt="Quarto logo" />
</div>

<h1 align="center">ZUFE-Thesis-Quarto</h1>

<p align="center">
  <a href="https://quarto.org/docs/extensions/"><img src="https://img.shields.io/badge/Extension-PDF%20%26%20Word-75aadb?logo=quarto&logoColor=white" alt="Quarto 扩展，支持 PDF 与 Word" /></a>
  <a href="https://github.com/zufe-thesis-toolkit/ZUFE-Thesis-Quarto/releases/latest"><img src="https://img.shields.io/github/v/release/zufe-thesis-toolkit/ZUFE-Thesis-Quarto?display_name=tag&label=Latest%20release" alt="Latest release" /></a>
  <a href="../LICENSE"><img src="https://img.shields.io/github/license/zufe-thesis-toolkit/ZUFE-Thesis-Quarto?label=License" alt="License" /></a>
</p>

<p align="center">用 Quarto Markdown 写浙江财经大学论文，保存后预览排版，同一份稿件可导出 PDF 和可编辑的 Word。</p>

<p align="center">
  <a href="https://quarto.glacia.fun/">官方网站</a> ·
  <a href="https://quarto.glacia.fun/guide.html">小白教程</a> ·
  <a href="https://quarto.glacia.fun/docs.html">参考文档</a> ·
  <a href="https://github.com/zufe-thesis-toolkit/ZUFE-Thesis-Quarto/releases/latest/download/zufe-thesis.zip">下载正式版</a> ·
  <a href="https://quarto.glacia.fun/preview/" target="_blank" rel="noopener noreferrer">预览正式版 PDF</a>
</p>

<p align="center">
  <img src="https://raw.githubusercontent.com/zufe-thesis-toolkit/.github/main/profile/assets/banner.svg" width="100%" alt="ZUFE Thesis Toolkit — 面向浙江财经大学的开源学术写作工具生态" />
</p>

## 一、快速开始

**3.0 使用 Quarto 内置的 Typst。** [论文版式](../_extensions/zufe-thesis/pdf/zufe-typst/SOURCES.md)随扩展安装，备好环境即可离线写作。PDF 和 Word 导出命令不变。[从 2.x 迁移旧稿](../docs/writing.md#62-旧稿与原生排版)。

> [!NOTE]
> 试用本分支时，直接在仓库根目录操作，或解压[本地打包](CONTRIBUTING.md#42-发行包与附件)的 `zufe-thesis.zip`。下方 `latest` 指向正式版。用本地包安装时，将命令中的网址换成 ZIP 的完整路径。

### 1.1 使用 Docker 生成第一份 PDF

1. 启动 [Docker Desktop](https://quarto.glacia.fun/guide.html#guide-step-1)。已有完整模板可跳到第 2 步。使用正式版请下载并解压 [zufe-thesis.zip](https://github.com/zufe-thesis-toolkit/ZUFE-Thesis-Quarto/releases/latest/download/zufe-thesis.zip)（[国内加速下载](https://gh-proxy.org/https://github.com/zufe-thesis-toolkit/ZUFE-Thesis-Quarto/releases/latest/download/zufe-thesis.zip)）。
2. 在包含 `index.qmd` 的目录打开系统终端，运行以下命令。首次构建需要联网。

   ```sh
   ./.docker/build.cmd --render
   ```

   若 macOS 或 Linux 提示脚本无执行权限，请按[解压后的权限说明](../docs/docker.md#21-首次构建)处理。

3. 打开 `_output/index.pdf` 查看示例。修改论文后，用[日常导出命令](../docs/docker.md#22-日常导出)重新生成 PDF，无需重建镜像。

> [!TIP]
> **保存后预览（3.0）**　在[开发容器](../docs/docker.md#一vs-code-预览)或装有 Quarto 的本机终端，进入项目根目录运行 `quarto run preview/live.ts`。打开终端中的完整链接，保存 QMD 即可查看变化。[网页预览](../docs/writing.md#13-保存后预览)不会改写成品 PDF。

> [!CAUTION]
> 请勿发布或分享含字体的本地镜像、归档和构建缓存。自动安装字体不能替代[字体授权](../docs/dependency.md#二字体与许可)。

### 1.2 使用本机 Quarto 生成 PDF

3.0 按[依赖说明](../docs/dependency.md)准备 Quarto 1.10.18+ 和字体，无需安装 TeX。使用 2.x 请看[旧版依赖](https://github.com/zufe-thesis-toolkit/ZUFE-Thesis-Quarto/blob/v2.2.0/docs/dependency.md)。

#### 1.2.1 新建论文

在空目录安装模板。

```sh
quarto use template https://github.com/zufe-thesis-toolkit/ZUFE-Thesis-Quarto/releases/latest/download/zufe-thesis.zip
```

进入含 `index.qmd` 的目录，运行以下命令生成 `_output/index.pdf`。

```sh
quarto render index.qmd --to zufe-thesis-pdf
```

#### 1.2.2 已有 Quarto 项目

在项目根目录安装扩展。

```sh
quarto add https://github.com/zufe-thesis-toolkit/ZUFE-Thesis-Quarto/releases/latest/download/zufe-thesis.zip
```

设置 `format: zufe-thesis-pdf`，运行 `quarto render index.qmd`。`quarto add` 仅安装扩展。需要预览时，把同版模板的 [`preview/`](../preview/) 复制到项目根目录。

### 1.3 导出 Word 文档

根据当前环境选择一条[导出命令](https://quarto.glacia.fun/guide.html#guide-export)，在项目根目录运行。

#### 1.3.1 系统终端（使用 Docker）

```sh
docker compose -f .docker/compose.yaml run --rm render quarto render index.qmd --to zufe-thesis-docx
```

#### 1.3.2 本机 Quarto 或开发容器终端

```sh
quarto render index.qmd --to zufe-thesis-docx
```

> [!NOTE]
> 用 Word 打开模板生成的 `_output/index.docx`，等待分页完成，右键单击目录，选择「更新域 → 更新整个目录」。桌面 Word 需要[本机字体](../docs/docx.md#二环境要求)。

## 二、撰写论文

### 2.1 填写封面信息

在 [`index.qmd`](../index.qmd) 顶部按[封面示例](https://quarto.glacia.fun/guide.html#guide-step-4)填写题目、作者和日期。学位、学院、专业和导师等信息写在 `zufe-thesis:` 下。学号须加引号，如 `student-id: "00123"`。

| 稿件 | `degree` | `report-style` |
| --- | --- | --- |
| 本科毕业论文 | `bachelor` | `0`（默认） |
| 本科专业实践一、二 | `bachelor` | `1` 或 `2` |
| 硕士论文 | `master` | 无需设置 |
| 博士占位模板（沿用硕士主体版式） | `doctor` | 无需设置 |

### 2.2 编写正文与引用文献

- 在 [`article/`](../article/) 中[分章写作](https://quarto.glacia.fun/docs.html#sec-structure)，在 `index.qmd` 中用 `include` 排列正文。摘要、结论、附录和致谢由模板自动定位。
- 用 `#`、`##`、`###` 标记章、节、小节。两字章名直接写 `# 引言`，正文和目录自动调整字间距。为[图表和公式](https://quarto.glacia.fun/docs.html#sec-writing)添加标识，如用 `@fig-workflow` 引用标有 `{#fig-workflow}` 的图片。
- 将文献存入 [`references.bib`](../references.bib)，在正文中用 `[@knuth1984]` [引用文献](https://quarto.glacia.fun/guide.html#guide-bib)。参考文献表自动生成。

### 2.3 生成匿名稿

在 `zufe-thesis:` 下设置 `anonymous: true` 并重新渲染。[匿名稿](../docs/options.md#四匿名输出)默认单独导出评阅表。若无需评阅表，设置 `review-form: none`。

> [!CAUTION]
> **盲审时只提交论文主文件。** 评阅表可能含身份信息。请自行检查正文、插图、参考文献和文档属性。

## 三、教程与参考

| 主题 | 图文教程 | 仓库文档 |
| --- | --- | --- |
| 安装与预览 | [从安装到首次导出](https://quarto.glacia.fun/guide.html) | [Docker 使用](../docs/docker.md) · [本机依赖](../docs/dependency.md) |
| 封面与参数 | [封面与摘要对照](https://quarto.glacia.fun/docs.html#sec-yaml) | [参数参考](../docs/options.md) |
| 正文与引用 | [标题、图表与公式](https://quarto.glacia.fun/guide.html#guide-step-5) | [写作示例与排错](../docs/writing.md) |
| Word 排版 | [更新目录与题注](https://quarto.glacia.fun/docs.html#sec-docx) | [Word 导出与跨页表格](../docs/docx.md) |

## 四、参与贡献与许可

[贡献指南](CONTRIBUTING.md) · [行为准则](CODE_OF_CONDUCT.md) · [反馈问题](https://github.com/zufe-thesis-toolkit/ZUFE-Thesis-Quarto/issues) · [自动检查](https://github.com/zufe-thesis-toolkit/ZUFE-Thesis-Quarto/actions)

本项目新增代码采用 [AGPL-3.0](../LICENSE)。PDF 复用 [ZUFE-Thesis-Typst](../_extensions/zufe-thesis/pdf/zufe-typst/SOURCES.md) 的版式，保留 [Apache-2.0](../_extensions/zufe-thesis/pdf/zufe-typst/LICENSE) 与原模板的 [MIT 许可](../_extensions/zufe-thesis/pdf/LICENSE)。

---

<div align="center">
  <p>Made with ❤️ by SeraphinaGlacia / Xinlei Zhou</p>
</div>
