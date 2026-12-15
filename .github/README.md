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

### 1.1 使用 Docker（推荐）

1. 启动 Docker Desktop，在 VS Code 中安装 **Dev Containers** 扩展。
2. 下载并解压 [zufe-thesis.zip](https://github.com/zufe-thesis-toolkit/ZUFE-Thesis-Quarto/releases/latest/download/zufe-thesis.zip)（[国内加速](https://gh-proxy.org/https://github.com/zufe-thesis-toolkit/ZUFE-Thesis-Quarto/releases/latest/download/zufe-thesis.zip)），用 VS Code 打开含 `index.qmd` 的文件夹。
3. 按 F1，执行 **Dev Containers: Reopen in Container**。首次启动需联网。
4. 打开 `index.qmd` 或任一章节，点击右上角的 **Preview**。右侧会打开 PDF，保存后自动刷新。

只需生成 PDF 时，可在解压目录的系统终端运行 `./.docker/build.cmd --render`。

### 1.2 使用本机 Quarto

装好 Quarto 1.10.18+ 和排版字体后，在空目录安装模板。

```sh
quarto use template https://github.com/zufe-thesis-toolkit/ZUFE-Thesis-Quarto/releases/latest/download/zufe-thesis.zip
```

用 VS Code 打开模板文件夹，安装 **Quarto** 扩展即可预览。

已有项目将 `quarto use template` 换成 `quarto add`，并设置 `format: zufe-thesis-pdf`。

## 二、撰写论文

在 `index.qmd` 顶部填写题目、作者和日期。学位、专业、导师等写在 `zufe-thesis:` 下。学号加引号，如 `student-id: "00123"`。

| 稿件 | `degree` | `report-style` |
| --- | --- | --- |
| 本科毕业论文 | `bachelor` | `0`（默认） |
| 本科专业实践一、二 | `bachelor` | `1` 或 `2` |
| 硕士论文 | `master` | 无需设置 |
| 博士占位模板（沿用硕士主体版式） | `doctor` | 无需设置 |

正文写在 `article/`，用 `#`、`##`、`###` 标记章、节、小节。文献存入 `references.bib`，在正文中用 `[@knuth1984]` 引用。

## 三、导出 PDF 或 Word

在容器或本机的项目根目录按需运行一条命令。

```sh
quarto render index.qmd --to zufe-thesis-pdf
quarto render index.qmd --to zufe-thesis-docx
```

成品为 `_output/index.pdf` 或 `_output/index.docx`。Word 分页完成后，右键单击目录，选择「更新域 → 更新整个目录」。

> [!CAUTION]
> **盲审只提交论文主文件。** 在 `zufe-thesis:` 下设置 `anonymous: true` 并重新导出。单独生成的评阅表含身份信息，无需时设置 `review-form: none`。另查正文、图片、文献和文档属性。

## 四、相关文档

- [Docker 使用](../docs/docker.md) · [本机安装与字体授权](../docs/dependency.md)
- [参数参考](../docs/options.md) · [写作与排错](../docs/writing.md) · [Word 导出](../docs/docx.md)
- [贡献指南](CONTRIBUTING.md) · [反馈问题](https://github.com/zufe-thesis-toolkit/ZUFE-Thesis-Quarto/issues)

## 五、许可

本项目新增代码采用 [AGPL-3.0](../LICENSE)。PDF 版式取自 [ZUFE-Thesis-Typst](../_extensions/zufe-thesis/pdf/zufe-typst/SOURCES.md)，保留 [Apache-2.0](../_extensions/zufe-thesis/pdf/zufe-typst/LICENSE) 和原模板的 [MIT 许可](../_extensions/zufe-thesis/pdf/LICENSE)。

使用前请确认字体授权，勿分享含字体的本地镜像和构建缓存。

---

<div align="center">
  <p>Made with ❤️ by SeraphinaGlacia / Xinlei Zhou</p>
</div>
