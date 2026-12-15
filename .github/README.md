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

1. 安装并启动 [Docker Desktop](https://quarto.glacia.fun/guide.html#guide-step-1)，在 [VS Code](https://code.visualstudio.com/) 安装 [Dev Containers](https://marketplace.visualstudio.com/items?itemName=ms-vscode-remote.remote-containers)。
2. 下载并解压 [zufe-thesis.zip](https://github.com/zufe-thesis-toolkit/ZUFE-Thesis-Quarto/releases/latest/download/zufe-thesis.zip)（[国内加速](https://gh-proxy.org/https://github.com/zufe-thesis-toolkit/ZUFE-Thesis-Quarto/releases/latest/download/zufe-thesis.zip)）。用 VS Code 打开含 `index.qmd` 的文件夹，按 F1，执行 **Dev Containers: Reopen in Container**。首次启动需联网。
3. 打开 `index.qmd` 或 `article/` 中的任一章节，点击右上角的 **Preview**，右侧自动打开 PDF。保存后预览自动刷新。

[系统终端使用 Docker](../docs/docker.md#二命令行) · [本机安装 Quarto](../docs/dependency.md) · [预览与排错](../docs/writing.md)

> [!CAUTION]
> 使用前请确认[字体授权](../docs/dependency.md#二字体与许可)。请勿分享含字体的本地镜像和构建缓存。

## 二、撰写论文

在 [`index.qmd`](../index.qmd) 顶部按[封面示例](https://quarto.glacia.fun/guide.html#guide-step-4)填写题目、作者和日期。学位、专业、导师等写在 `zufe-thesis:` 下。学号加引号，如 `student-id: "00123"`。

| 稿件 | `degree` | `report-style` |
| --- | --- | --- |
| 本科毕业论文 | `bachelor` | `0`（默认） |
| 本科专业实践一、二 | `bachelor` | `1` 或 `2` |
| 硕士论文 | `master` | 无需设置 |
| 博士占位模板（沿用硕士主体版式） | `doctor` | 无需设置 |

- 在 [`article/`](../article/) 中[分章写作](https://quarto.glacia.fun/docs.html#sec-structure)，用 `#`、`##`、`###` 标记章、节、小节。
- 给[图表和公式](https://quarto.glacia.fun/docs.html#sec-writing)加标识。如图片写 `{#fig-workflow}`，正文用 `@fig-workflow` 引用。
- 文献放入 [`references.bib`](../references.bib)，正文用 `[@knuth1984]` [引用](https://quarto.glacia.fun/guide.html#guide-bib)。

## 三、导出 PDF 或 Word

在开发容器或本机 Quarto 的项目根目录，按需运行一条[导出命令](https://quarto.glacia.fun/guide.html#guide-export)。

```sh
quarto render index.qmd --to zufe-thesis-pdf
quarto render index.qmd --to zufe-thesis-docx
```

打开 `_output/index.pdf` 或 `_output/index.docx`。Word 分页后，右键单击目录，选择「更新域 → 更新整个目录」。

> [!CAUTION]
> [盲审](../docs/options.md#四匿名输出)时，在 `zufe-thesis:` 下设置 `anonymous: true` 并重新导出。**只提交论文主文件。** 单独生成的评阅表含身份信息，无需时设置 `review-form: none`。另查正文、图片、文献和文档属性。

## 四、教程与参考

| 主题 | 图文教程 | 仓库文档 |
| --- | --- | --- |
| 安装与预览 | [从安装到首次导出](https://quarto.glacia.fun/guide.html) | [Docker 使用](../docs/docker.md) · [本机依赖](../docs/dependency.md) |
| 封面与参数 | [封面与摘要对照](https://quarto.glacia.fun/docs.html#sec-yaml) | [参数参考](../docs/options.md) |
| 正文与引用 | [标题、图表与公式](https://quarto.glacia.fun/guide.html#guide-step-5) | [写作示例与排错](../docs/writing.md) |
| Word 排版 | [更新目录与题注](https://quarto.glacia.fun/docs.html#sec-docx) | [Word 导出与跨页表格](../docs/docx.md) |

## 五、参与贡献与许可

[贡献指南](CONTRIBUTING.md) · [行为准则](CODE_OF_CONDUCT.md) · [反馈问题](https://github.com/zufe-thesis-toolkit/ZUFE-Thesis-Quarto/issues) · [自动检查](https://github.com/zufe-thesis-toolkit/ZUFE-Thesis-Quarto/actions)

本项目新增代码采用 [AGPL-3.0](../LICENSE)。PDF 复用 [ZUFE-Thesis-Typst](../_extensions/zufe-thesis/pdf/zufe-typst/SOURCES.md) 的版式，保留 [Apache-2.0](../_extensions/zufe-thesis/pdf/zufe-typst/LICENSE) 与原模板的 [MIT 许可](../_extensions/zufe-thesis/pdf/LICENSE)。

---

<div align="center">
  <p>Made with ❤️ by SeraphinaGlacia / Xinlei Zhou</p>
</div>
