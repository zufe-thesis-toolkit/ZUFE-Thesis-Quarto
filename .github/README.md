<div align="center">
  <img src="../_extensions/zufe-thesis/pdf/zufe-quarto-assets/InitFile/bachelor/schoolLogo.png" width="190" alt="浙江财经大学校徽" />
  <br />
  <img src="https://quarto.org/assets/images/quarto.png" height="45" alt="Quarto logo" />
</div>

<h1 align="center">ZUFE-Thesis-Quarto</h1>

<p align="center">
  <a href="https://quarto.org/docs/extensions/"><img src="https://img.shields.io/badge/Extension-ZUFE%20thesis%20PDF-75aadb?logo=quarto&logoColor=white" alt="Quarto extension: thesis PDF" /></a>
  <a href="https://github.com/zufe-thesis-toolkit/ZUFE-Thesis-Quarto/releases/latest"><img src="https://img.shields.io/github/v/release/zufe-thesis-toolkit/ZUFE-Thesis-Quarto?display_name=tag&label=Latest%20release" alt="Latest release" /></a>
  <a href="https://github.com/zufe-thesis-toolkit/ZUFE-Thesis-Quarto/blob/main/LICENSE"><img src="https://img.shields.io/github/license/zufe-thesis-toolkit/ZUFE-Thesis-Quarto?label=License" alt="License" /></a>
  <a href="https://github.com/zufe-thesis-toolkit/ZUFE-Thesis-Quarto"><img src="https://img.shields.io/github/stars/zufe-thesis-toolkit/ZUFE-Thesis-Quarto?style=social" alt="GitHub stars" /></a>
</p>

<p align="center">用 Quarto Markdown 撰写浙江财经大学论文，基于 <a href="https://github.com/sqsssq/ZUFE-Thesis">ZUFE-Thesis</a> 的 LaTeX 排版渲染 PDF。</p>

<p align="center">封面信息填 YAML，正文写 QMD，文献存 BibTeX，无需手写常规 LaTeX。</p>

## 一、快速开始

> [!NOTE]
> 推荐使用 [Docker 环境](../docs/docker.md)：工具与指定字体在镜像中统一准备，宿主机无需安装 Quarto、TeX 或字体。

以下为直接使用 Quarto 的流程。

> [!CAUTION]
> 为了使扩展正常工作，请先准备 Quarto 1.10.18+、XeLaTeX、配套的 BibLaTeX/Biber、所需宏包，以及中易宋体／黑体／楷体／仿宋、隶书和 Times New Roman 四字形。字体可直接放入扩展的 `pdf/zufe-quarto-assets/fonts/` 文件夹，详见[依赖说明](../docs/dependency.md)。

### 1.1 安装写作模板

在空目录执行：

```sh
mkdir my-thesis
cd my-thesis
quarto use template https://github.com/zufe-thesis-toolkit/ZUFE-Thesis-Quarto/releases/latest/download/zufe-thesis.zip
```

若已有论文项目，只需安装扩展，再设置 `format: zufe-thesis-pdf`：

```sh
quarto add https://github.com/zufe-thesis-toolkit/ZUFE-Thesis-Quarto/releases/latest/download/zufe-thesis.zip
```

开发版可将上述 ZIP 地址换成 `zufe-thesis-toolkit/ZUFE-Thesis-Quarto`，它跟随仓库默认分支的最新提交。

### 1.2 写作与渲染

修改 `index.qmd` 顶部的封面信息，在 `article/` 写正文，在 `references.bib` 保存文献，然后渲染：

```sh
quarto render index.qmd --to zufe-thesis-pdf
```

模板项目输出为 `_output/index.pdf`。

### 1.3 导出 Word

同一份 QMD 也可导出可编辑 Word：

```sh
quarto render index.qmd --to zufe-thesis-docx
```

输出为 `_output/index.docx`。在 Word 中等待分页完成后，更新整个目录。
支持内容与环境要求见 [Word 导出说明](../docs/docx.md)。

## 二、`index.qmd` 中 YAML 基本参数设置

修改 `index.qmd` 顶部 YAML。下面保留常用字段（输出格式已由 starter 的 `_quarto.yml` 配置）：

```yaml
---
title: "基于 Quarto 的论文写作方法"  # 中文封面题目
author: "张同学"  # 作者姓名
date: "2026-06-01"  # 完成日期，使用 YYYY-MM-DD 格式
bibliography: references.bib  # 参考文献的 BibTeX 文件路径
zufe-thesis:  # 论文模板的专用设置
  degree: bachelor  # 学位类型：bachelor 本科、master 硕士、doctor 博士占位模板
  report-style: 0  # 本科类型：0 毕业论文，1 / 2 专业实践；硕博无需设置
  anonymous: false  # 是否生成匿名稿，true 开启、false 关闭
  review-form: append  # 评阅表默认附在文末
  title-en: "Thesis Writing with Quarto"  # 英文题目
  subtitle: "从源文件到 PDF"  # 中文副标题
  subtitle-en: "From Source Files to PDF"  # 英文副标题
  department: "金融学院"  # 所在学院
  major: "金融学"  # 专业名称
  student-id: "202200000001"  # 学号，保留引号以免丢失前导零
  supervisor: "李老师"  # 指导教师姓名
  class: "金融学2201"  # 班级名称
  keywords-cn: [论文写作, 协作, 可复现]  # 中文关键词列表
  keywords-en: [Thesis writing, Collaboration, Reproducibility]  # 英文关键词列表
---
```

详情可见 [`index.qmd`](https://github.com/zufe-thesis-toolkit/ZUFE-Thesis-Quarto/blob/main/index.qmd)

| 用途 | `degree` | `report-style` |
| --- | --- | --- |
| 本科毕业论文 | `bachelor` | `0`（默认） |
| 本科专业实践 1 / 2 | `bachelor` | `1` / `2` |
| 硕士论文 | `master` | 无需设置 |
| 博士占位模板 | `doctor` | 无需设置 |

没有副标题时省略 `subtitle`。中英文完成年月由 `date` 生成，摘要独立标题用 `abstract-title`。

`anonymous: true` 会替换封面身份信息、省略致谢和封底；声明与扉页仍按学位类型输出。YAML 作者可以照常填写，匿名 PDF 不自动写入作者属性。

评阅表默认附在文末（`append`）。选 `separate` 会在论文旁生成 `*-review.pdf` 或可编辑的 `*-review.docx`，格式跟随渲染命令。选 `none` 可省略。匿名稿遇到默认值或 `append` 会在终端提示并单独生成评阅表，送盲审时只提交论文主文件。

五类稿件的排版以[上游 LaTeX 模板 v2.0.2](https://github.com/sqsssq/ZUFE-Thesis/tree/02095c182db4d356538eb7ac5dad36e133b4ce89) 为基准。上游博士模板沿用硕士主体版式并替换学位称谓。

全部选项见[参数参考](https://github.com/zufe-thesis-toolkit/ZUFE-Thesis-Quarto/blob/main/docs/options.md)。

## 三、最佳写作实践

> [!TIP]
> `article/` 只是存放正文源文件的示例目录，文件名和拆分方式不受限制，扩展中的样式仅为示例。
>
> 用户可以按章节、较大的内容单元或协作分工拆成多个 `.qmd` 文件，再在 `index.qmd` 中按需要的阅读顺序引入；普通正文会按该顺序排列；但摘要、附录和致谢等特殊内容仍由扩展放在固定位置。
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
{{< include article/appendix.qmd >}}
{{< include article/acknowledgements.qmd >}}
```

详情可见 [`index.qmd`](https://github.com/zufe-thesis-toolkit/ZUFE-Thesis-Quarto/blob/main/index.qmd#L26-L36)

### 3.2 双语摘要

**双语摘要**写在 `article/abstract.qmd`，两个内容块并列，不需要另加摘要标题：

```markdown
::: {.abstract-cn}
本文介绍使用 Quarto 协作撰写论文的方法。
:::

::: {.abstract-en}
This paper introduces collaborative thesis writing with Quarto.
:::
```

详情可见 [`article/abstract.qmd`](https://github.com/zufe-thesis-toolkit/ZUFE-Thesis-Quarto/blob/main/article/abstract.qmd#L1-L11)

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

详情可见 [`article/method.qmd`](https://github.com/zufe-thesis-toolkit/ZUFE-Thesis-Quarto/blob/main/article/method.qmd#L1-L32) 和 [`references.bib`](https://github.com/zufe-thesis-toolkit/ZUFE-Thesis-Quarto/blob/main/references.bib#L1-L15)

> [!NOTE]
> 标题层级、图表标签与 `@...` 引用都是 Quarto 通用语法。编号则会自动生成，不需要手动编辑“图 2.1”。
>
> 本扩展按原 LaTeX 模板要求，把图注排在图下、表题排在表上。

### 3.4 附录

**附录**写入 `article/appendix.qmd`，`title` 只写名称，扩展按顺序生成附录 A、B……及各附录内的图表公式编号：

```markdown
::: {.thesis-appendix title="补充材料"}
这里写补充推导、数据或代码。
:::
```

详情可见 [`article/appendix.qmd`](https://github.com/zufe-thesis-toolkit/ZUFE-Thesis-Quarto/blob/main/article/appendix.qmd#L1-L61)

### 3.5 致谢

**致谢**写入 `article/acknowledgements.qmd`：

```markdown
::: {.acknowledgements}
感谢在论文写作中给予帮助的老师和同学。
:::
```

详情可见 [`article/acknowledgements.qmd`](https://github.com/zufe-thesis-toolkit/ZUFE-Thesis-Quarto/blob/main/article/acknowledgements.qmd#L1-L5)

> [!NOTE]
> 普通正文按 include 顺序排列；摘要、附录和致谢由扩展放到固定位置。附录可有多个，本科实践和匿名模式会省略致谢。完成后回到根目录渲染 `index.qmd`，检查最终 PDF。

## 四、相关文档

- [Docker 使用](../docs/docker.md)：构建、VS Code 预览和命令行渲染。
- [依赖说明](../docs/dependency.md)：本机工具、宏包、字体来源与许可。
- [参数参考](../docs/options.md)与[写作指南](../docs/writing.md)：配置、正文组织和排版示例。
- [开发与验收](CONTRIBUTING.md)、[CI](https://github.com/zufe-thesis-toolkit/ZUFE-Thesis-Quarto/actions)、[Releases](https://github.com/zufe-thesis-toolkit/ZUFE-Thesis-Quarto/releases)。

新增代码使用 [AGPL-3.0](../LICENSE)；上游模板保留 [MIT](../_extensions/zufe-thesis/pdf/LICENSE-MIT)。

---

<div align="center">
  <p>Made with ❤️ by SeraphinaGlacia / Xinlei Zhou</p>
</div>
