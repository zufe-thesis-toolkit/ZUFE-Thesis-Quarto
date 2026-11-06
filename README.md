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

## 一、快速开始

宿主机只需可运行 Linux 容器的 Docker 与 Compose 2.22 或更新版本。Quarto、XeLaTeX、Biber、宏包和验证工具全部由镜像提供；原模板的五个中文字形与 Times New Roman 四个字形在运行时自动下载，无需安装或提供本机字体。

### 1.1 获取项目并生成 PDF

在 macOS、Linux 或 Windows 的 WSL 终端执行：

```sh
git clone https://github.com/SeraphinaGlacia/ZUFE-Thesis-Quarto.git
cd ZUFE-Thesis-Quarto
docker compose -f .docker/compose.yaml run --build --rm --user "$(id -u):$(id -g)" render
```

这条命令构建 TeX 基础镜像与 Quarto 派生镜像，自动准备字体，再渲染 `index.qmd`。输出为 `_output/index.pdf`。基础镜像也可单独供上游 LaTeX 工程使用，见 [Docker 环境](docs/docker.md)。

首次字体下载约 **60.1 MB**，保存在独立的 `zufe-fonts` 数据卷中；镜像构建还需下载工具和宏包。已有完整字体缓存时只做核验，论文始终在关闭网络的容器内编译。字体不随源码、镜像或发行包分发；官方来源与私有缓存不等于已取得独立 Linux 使用许可，见[字体许可说明](docs/font-licensing-review.md)。

### 1.2 日常写作

修改 `index.qmd` 的封面信息和 `article/` 的正文，然后去掉首次构建参数再次渲染：

```sh
docker compose -f .docker/compose.yaml run --rm --user "$(id -u):$(id -g)" render
```

指定其他入口时，在服务名后传入完整的 Quarto 命令：

```sh
docker compose -f .docker/compose.yaml run --rm --user "$(id -u):$(id -g)" render \
  quarto render other.qmd --to zufe-thesis-pdf
```

写作文件、文献和图片保存在项目目录，字体缓存与镜像独立，重建镜像会复用缓存。缓存核验和固定排版基线见[字体准备](docs/font.md)。需要在已有 Quarto 项目中单独安装扩展时，可使用 Release ZIP；安装包不包含字体，运行环境须另行准备。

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
- [Docker 环境](docs/docker.md)：镜像分层、运行参数与上游 LaTeX 工程。
- [字体准备](docs/font.md)：原版字体获取、私有缓存与字体核验。
- [开发指南](CONTRIBUTING.md)：容器检查、打包与 CI。
- [CI](https://github.com/SeraphinaGlacia/ZUFE-Thesis-Quarto/actions)、[Releases](https://github.com/SeraphinaGlacia/ZUFE-Thesis-Quarto/releases)。

新增代码使用 [AGPL-3.0](https://github.com/SeraphinaGlacia/ZUFE-Thesis-Quarto/blob/main/LICENSE)；上游模板保留 [MIT](https://github.com/SeraphinaGlacia/ZUFE-Thesis-Quarto/blob/main/_extensions/zufe-thesis/LICENSE.upstream)。

---

<div align="center">
  <p>Made with ❤️ by SeraphinaGlacia / Xinlei Zhou</p>
</div>
