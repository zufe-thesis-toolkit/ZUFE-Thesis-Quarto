<div align="center">
  <img src="_extensions/zufe-thesis/zufe-quarto-assets/InitFile/bachelor/schoolLogo.png" width="190" alt="浙江财经大学校徽" />
  <br />
  <img src="https://quarto.org/assets/images/quarto.png" height="45" alt="Quarto logo" />
</div>

<h1 align="center">ZUFE-Thesis-Quarto</h1>

<p align="center">
  <a href="https://quarto.org/docs/extensions/"><img src="https://img.shields.io/badge/Extension-ZUFE%20thesis%20PDF-75aadb?logo=quarto&logoColor=white" alt="Quarto extension: thesis PDF" /></a>
  <a href="https://github.com/SeraphinaGlacia/ZUFE-Thesis-Quarto/releases/latest"><img src="https://img.shields.io/github/v/release/SeraphinaGlacia/ZUFE-Thesis-Quarto?display_name=tag&label=Latest%20release" alt="Latest release" /></a>
  <a href="https://github.com/SeraphinaGlacia/ZUFE-Thesis-Quarto/blob/main/LICENSE"><img src="https://img.shields.io/github/license/SeraphinaGlacia/ZUFE-Thesis-Quarto?label=License" alt="License" /></a>
  <a href="https://github.com/SeraphinaGlacia/ZUFE-Thesis-Quarto"><img src="https://img.shields.io/github/stars/SeraphinaGlacia/ZUFE-Thesis-Quarto?style=social" alt="GitHub stars" /></a>
</p>

<p align="center">用 Quarto Markdown 撰写浙江财经大学论文，基于 <a href="https://github.com/sqsssq/ZUFE-Thesis">ZUFE-Thesis</a> 的 LaTeX 排版渲染 PDF。</p>

<p align="center">封面信息填 YAML，正文写 QMD，文献存 BibTeX，无需手写常规 LaTeX。</p>

<div align="center">

<details>
<summary>点击观看：54 秒体验从写作到 PDF</summary>

![从安装模板、编写 QMD 到预览论文 PDF 的 54 秒演示](docs/media/writing-demo.gif)

</details>

</div>

## 一、快速开始

> [!WARNING]
>
> 本项目目前仅维护和验证 macOS；不提供 Windows、Linux 或 WSL 的支持承诺。
>
> 这不代表其他平台一定无法使用，但用户需自行准备 XeLaTeX、TeX 宏包及配套的 BibLaTeX/Biber，并检查最终 PDF。

> [!NOTE]
>
> macOS 也可以使用完整 TeX Live、MacTeX 或 TinyTeX；BasicTeX 只是 TeX Live 的精简发行版。安装脚本只服务于推荐方案，使用其他方案可自行管理依赖、跳过脚本。

<details>
<summary>想使用 TinyTeX 或其他 TeX 发行版？</summary>

> 若选择 Quarto 管理的 TinyTeX，先执行 `quarto install tinytex`，再将论文项目 `_quarto.yml` 中的 `format` 改为下列配置（也可写入 `index.qmd` 的 YAML），覆盖扩展默认值，无需修改 `_extensions/`：
>
> ```yaml
> format:
>   zufe-thesis-pdf:
>     latex-tinytex: true
>     latex-auto-install: true
> ```
>
> 前者允许使用 TinyTeX，后者允许渲染时联网补装缺失宏包；这两个参数不会自行安装 TinyTeX。使用其他 TeX 发行版时，自行确保 XeLaTeX、宏包与 BibLaTeX/Biber 配套可用。详见 [Quarto PDF 引擎说明](https://quarto.org/docs/output-formats/pdf-engine.html)。

</details>

### 1.1 安装依赖工具

> [!CAUTION]
> 扩展不在线分发字体文件。首次使用请确认字体准备完毕。可参考[字体设置](docs/font.md)准备字体。注意：更新扩展前需要备份离线字体，更新后放回。

以下按推荐 macOS 工作流配置：[Quarto 1.10.18+](https://quarto.org/docs/get-started/) 负责渲染，BasicTeX/MacTeX 提供 TeX 引擎，Homebrew 提供 Biber，额外宏包装入用户目录。

先安装 [Homebrew](https://brew.sh/)，再安装缺少的基础软件；已有可用的 TeX Live 或 MacTeX，无论通过何种方式安装，都无需重复安装 BasicTeX：

```sh
brew install --cask quarto
brew install --cask basictex
brew install biber python
```

首次安装 BasicTeX 后重新打开终端，确认环境可用：

```sh
quarto check
```

### 1.2 安装模版扩展

在空目录安装最新版本的写作模板：

```sh
mkdir my-thesis
cd my-thesis
# 从最新 Release 安装（稳定版）
quarto use template https://github.com/SeraphinaGlacia/ZUFE-Thesis-Quarto/releases/latest/download/zufe-thesis.zip
# 或从 main 分支最新提交安装（开发版）
quarto use template SeraphinaGlacia/ZUFE-Thesis-Quarto
```

或者，对于已有论文项目，可只安装扩展：

```sh
# 从最新 Release 安装（稳定版）
quarto add https://github.com/SeraphinaGlacia/ZUFE-Thesis-Quarto/releases/latest/download/zufe-thesis.zip
# 或从 main 分支最新提交安装（开发版）
quarto add SeraphinaGlacia/ZUFE-Thesis-Quarto
```

随后设置 `format: zufe-thesis-pdf`。

<details>
<summary>模板附带的 Git 忽略规则</summary>

> `use template` 会附带 `.gitignore`，默认忽略预览缓存、输出 PDF、生成的 TeX 和复制的排版资源，写作源文件仍可正常提交。注意：入口改名或移动时，按[写作说明](docs/writing.md#入口改名移动与-git)修正路径。`add` 命令不会改动已有项目的 `.gitignore`。

</details>

> [!TIP]
> 需要固定扩展版本以复现论文时，可以保存该 Release 的 ZIP，并改用本地路径安装。

### 1.3 运行环境检查与宏包安装脚本（仅限 macOS）

扩展附带适用于上述 macOS 方案的环境检查与宏包安装脚本。在首次渲染前可手动运行：

```bash
bash _extensions/zufe-thesis/install-tex.sh
```

脚本在用户目录补装缺失宏包，并按扩展的字体配置试编译。检查参数、安装位置与故障处理见[常见问题](docs/faq.md#macos-环境检查与宏包补装)。

### 1.4 渲染 PDF

最后渲染 PDF：

```sh
quarto render index.qmd --to zufe-thesis-pdf
```

## 二、YAML 基本参数设置

修改 `index.qmd` 顶部 YAML。下面保留常用字段；输出格式已由 starter 的 `_quarto.yml` 配置：

```yaml
---
title: "基于 Quarto 的论文写作方法"
author: "张同学"
date: "2026-06-01"
date-format: "YYYY年M月"
bibliography: references.bib
zufe-thesis:
  degree: bachelor
  report-style: 0
  anonymous: false
  title-en: "Thesis Writing with Quarto"
  subtitle-enabled: true
  subtitle: "从源文件到 PDF"
  subtitle-en: "From Source Files to PDF"
  department: "金融学院"
  major: "金融学"
  student-id: "202200000001"
  supervisor: "李老师"
  class: "金融学2201"
  date-en: "June 2026"
  keywords-cn: [论文写作, 协作, 可复现]
  keywords-en: [Thesis writing, Collaboration, Reproducibility]
---
```

详情可见 [`index.qmd`](https://github.com/SeraphinaGlacia/ZUFE-Thesis-Quarto/blob/main/index.qmd#L1-L24)

| 用途 | `degree` | `report-style` |
| --- | --- | --- |
| 本科毕业论文 | `bachelor` | `0`（默认） |
| 本科专业实践 1 / 2 | `bachelor` | `1` / `2` |
| 硕士论文 | `master` | 无需设置 |
| 博士占位模板 | `doctor` | 无需设置 |

没有副标题时设 `subtitle-enabled: false`；自由中文日期可用 `date-cn`，摘要独立标题用 `abstract-title`，`provenance: false` 关闭模板来源元数据。

`anonymous: true` 会替换封面身份信息、省略致谢和封底、关闭模板来源元数据；声明与扉页仍按学位类型输出。YAML 作者可以照常填写，匿名 PDF 不自动写入作者属性；正文、图片和自行设置的元数据仍需检查。

博士页面仍沿用硕士占位资源（依照上游设置），仅替换学位称谓，最终格式请以所在院系要求为准。

全部选项见[参数参考](https://github.com/SeraphinaGlacia/ZUFE-Thesis-Quarto/blob/main/docs/options.md)。

## 三、最佳写作实践

> [!TIP]
> `article/` 只是存放正文源文件的示例目录，文件名和拆分方式不受限制，扩展中的样式仅为示例。
>
> 用户可以按章节、较大的内容单元或协作分工拆成多个 `.qmd` 文件，再在 `index.qmd` 中按需要的阅读顺序引入；普通正文会按该顺序排列；但摘要、结论、附录和致谢等特殊内容仍由扩展放在固定位置。
>
> 文献条目统一维护在 `references.bib`，可以包含多篇文献；在正文中按文献键引用即可，无需在 `index.qmd` 中逐篇引入文献。

### 3.1 在 `index.qmd` 中构建章节顺序

`index.qmd` 在 YAML 后按顺序引入文件，各章不需要重复写 YAML。

`#`、`##`、`###` 分别是章、节、小节，资源路径则会按根目录组织。

```markdown
{{< include article/abstract.qmd >}}
{{< include article/introduction.qmd >}}
{{< include article/method.qmd >}}
{{< include article/results.qmd >}}
{{< include article/conclusion.qmd >}}
{{< include article/appendix.qmd >}}
{{< include article/acknowledgements.qmd >}}
```

详情可见 [`index.qmd`](https://github.com/SeraphinaGlacia/ZUFE-Thesis-Quarto/blob/main/index.qmd#L26-L36)

### 3.2 双语摘要

> [!WARNING]
> 该章节为特殊章节，会由扩展自动确定其在 PDF 中的位置。

**双语摘要**写在 `article/abstract.qmd`，两个内容块并列，不需要另加摘要标题：

```markdown
::: {.abstract-cn}
本文介绍使用 Quarto 协作撰写论文的方法。
:::

::: {.abstract-en}
This paper introduces collaborative thesis writing with Quarto.
:::
```

详情可见 [`article/abstract.qmd`](https://github.com/SeraphinaGlacia/ZUFE-Thesis-Quarto/blob/main/article/abstract.qmd#L1-L11)

### 3.3 图、表、公式与引用

**图、表、公式与引用**可这样写在 `article/method.qmd`；**文献引用**写入 `references.bib`，正文使用 `[@文献键]`，参考文献页会自动生成。

图片和文献键均来自 starter，标签用来自动编号与交叉引用，如：

```markdown
# 研究方法 {#sec-method}

## 工作流程

![论文生成流程](assets/workflow.pdf){#fig-workflow width=90%}

| 文件 | 用途 |
| --- | --- |
| QMD | 保存正文 |
| BibTeX | 保存文献 |

: 文件分工 {#tbl-files}

$$
\bar{x}=\frac{1}{n}\sum_{i=1}^{n}x_i
$$ {#eq-mean}

流程见 @fig-workflow，文件分工见 @tbl-files，均值见 @eq-mean。
已有文献可这样引用 [@knuth1984]。
```

详情可见 [`article/method.qmd`](https://github.com/SeraphinaGlacia/ZUFE-Thesis-Quarto/blob/main/article/method.qmd#L1-L32) 和 [`references.bib`](https://github.com/SeraphinaGlacia/ZUFE-Thesis-Quarto/blob/main/references.bib#L1-L15)

> [!NOTE]
> 标题层级、图表标签与 `@...` 引用都是 Quarto 通用语法。编号则会自动生成，不需要手动编辑“图 2.1”。
>
> 本扩展按原 LaTeX 模板要求，把图注排在图下、表题排在表上。

### 3.4 结论

> [!WARNING]
> 该章节为特殊章节，会由扩展自动确定其在 PDF 中的位置。

**结论**写入 `article/conclusion.qmd`。扩展会将其置于普通正文之后、参考文献之前，单独起页、不加章号，并进入目录：

```markdown
::: {.thesis-conclusion}
这里总结研究结果、创新点与展望。
:::
```

只允许一个结论块，不需要另写 `# 结论`。

### 3.5 附录

> [!WARNING]
> 该章节为特殊章节，会由扩展自动确定其在 PDF 中的位置。

**附录**写入 `article/appendix.qmd`，`title` 只写名称，扩展按顺序生成附录 A、B……及各附录内的图表公式编号：

```markdown
::: {.thesis-appendix title="补充材料"}
这里写补充推导、数据或代码。
:::
```

详情可见 [`article/appendix.qmd`](https://github.com/SeraphinaGlacia/ZUFE-Thesis-Quarto/blob/main/article/appendix.qmd#L1-L61)

### 3.6 致谢

> [!WARNING]
> 该章节为特殊章节，会由扩展自动确定其在 PDF 中的位置。

**致谢**写入 `article/acknowledgements.qmd`：

```markdown
::: {.acknowledgements}
感谢在论文写作中给予帮助的老师和同学。
:::
```

详情可见 [`article/acknowledgements.qmd`](https://github.com/SeraphinaGlacia/ZUFE-Thesis-Quarto/blob/main/article/acknowledgements.qmd#L1-L5)

> [!NOTE]
> 正如上文所述，在渲染时，普通正文按 `index.qmd` 中的 include 顺序排列，但摘要、结论、附录和致谢由扩展放置到固定位置。附录可有多个，本科实践和匿名模式会省略致谢。完成后回到根目录渲染 `index.qmd`，检查最终 PDF。

## 四、相关文档

- [参数参考](https://github.com/SeraphinaGlacia/ZUFE-Thesis-Quarto/blob/main/docs/options.md)：配置字段、内容块及匿名规则。
- [写作示例](https://github.com/SeraphinaGlacia/ZUFE-Thesis-Quarto/blob/main/docs/writing.md)：分章、摘要、引用、附录和高级 LaTeX。
- [常见问题](https://github.com/SeraphinaGlacia/ZUFE-Thesis-Quarto/blob/main/docs/faq.md)：环境、日期、字体与参考文献问题。
- [开发指南](https://github.com/SeraphinaGlacia/ZUFE-Thesis-Quarto/blob/main/CONTRIBUTING.md)：本地检查、提交与 CI 流程。
- [CI](https://github.com/SeraphinaGlacia/ZUFE-Thesis-Quarto/actions)、[Releases](https://github.com/SeraphinaGlacia/ZUFE-Thesis-Quarto/releases)。

新增代码使用 [AGPL-3.0](https://github.com/SeraphinaGlacia/ZUFE-Thesis-Quarto/blob/main/LICENSE)；上游模板保留 [MIT](https://github.com/SeraphinaGlacia/ZUFE-Thesis-Quarto/blob/main/_extensions/zufe-thesis/LICENSE.upstream)。

---

<div align="center">
  <p>Made with ❤️ by SeraphinaGlacia / Xinlei Zhou</p>
</div>
