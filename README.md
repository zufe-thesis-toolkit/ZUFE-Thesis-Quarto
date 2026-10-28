# ZUFE-Thesis-Quarto

## 一、简介

用 Quarto Markdown 撰写浙江财经大学论文，沿用 [ZUFE-Thesis v1.2.1](https://github.com/sqsssq/ZUFE-Thesis/tree/v1.2.1) 的 LaTeX 排版生成 PDF。封面信息填 YAML，正文写 QMD，文献存 BibTeX，无需手写常规 LaTeX。

## 二、快速开始

安装 [Quarto 1.10.18+](https://quarto.org/docs/get-started/)（macOS 可用 `brew install --cask quarto`）。已有 TeX Live/MacTeX 可复用；没有 TeX 时先运行：

```sh
quarto install tinytex
quarto check
```

在空目录安装最新 Release 的写作模板：

```sh
mkdir my-thesis
cd my-thesis
quarto use template https://github.com/SeraphinaGlacia/ZUFE-Thesis-Quarto/releases/latest/download/zufe-thesis.zip
```

扩展附带 **TeX 宏包安装脚本**。macOS/Linux（含 WSL）可在首次渲染前手动运行：

```sh
bash _extensions/zufe-thesis/install-tex.sh
```

脚本检查已有 TinyTeX/TeX Live/MacTeX 环境，自动补装缺少的宏包，可重复运行；只检查时在命令末尾加 `--check`。Windows 原生环境跳过此步，联网渲染时由 Quarto 按需补包。环境选择与故障处理见[常见问题](https://github.com/SeraphinaGlacia/ZUFE-Thesis-Quarto/blob/main/docs/faq.md#宏包预装可选)。

最后渲染 PDF：

```sh
quarto render index.qmd --to zufe-thesis-pdf
```

已有源码可直接在仓库根目录执行渲染命令。用 VS Code 打开整个文件夹：`index.qmd` 填信息，`article/` 写章节，`assets/` 放图片；输出是 `_output/index.pdf`。首次渲染可能联网补齐 TeX 宏包。

已有论文项目只安装扩展：

```sh
quarto add https://github.com/SeraphinaGlacia/ZUFE-Thesis-Quarto/releases/latest/download/zufe-thesis.zip
```

随后设置 `format: zufe-thesis-pdf`。需要固定版本以复现论文时，保存该 Release 的 ZIP，并改用本地路径安装。TeX 环境检查与宏包预装见[常见问题](https://github.com/SeraphinaGlacia/ZUFE-Thesis-Quarto/blob/main/docs/faq.md)。

## 三、参数设置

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

| 用途 | `degree` | `report-style` |
| --- | --- | --- |
| 本科毕业论文 | `bachelor` | `0`（默认） |
| 本科专业实践 1 / 2 | `bachelor` | `1` / `2` |
| 硕士论文 | `master` | 无需设置 |
| 博士占位模板 | `doctor` | 无需设置 |

没有副标题时设 `subtitle-enabled: false`；自由中文日期可用 `date-cn`，摘要独立标题用 `abstract-title`，`provenance: false` 关闭模板溯源元数据。`anonymous: true` 会清理封面身份和 PDF 元数据，省略声明、扉页、致谢及封底；正文与图片仍需自行检查。全部选项见[参数参考](https://github.com/SeraphinaGlacia/ZUFE-Thesis-Quarto/blob/main/docs/options.md)。

**博士页面仍沿用硕士占位资源，仅替换学位称谓。** 本扩展只适配 PDF，最终格式以所在院系要求为准。

## 四、最佳实例

`index.qmd` 在 YAML 后按顺序引入文件；各章不重复写 YAML。`#`、`##`、`###` 分别是章、节、小节，资源路径按根目录组织。

```markdown
{{< include article/abstract.qmd >}}
{{< include article/introduction.qmd >}}
{{< include article/method.qmd >}}
{{< include article/results.qmd >}}
{{< include article/appendix.qmd >}}
{{< include article/acknowledgements.qmd >}}
```

**双语摘要**写在 `article/abstract.qmd`，两个内容块并列，不另加摘要标题：

```markdown
::: {.abstract-cn}
本文介绍使用 Quarto 协作撰写论文的方法。
:::

::: {.abstract-en}
This paper introduces collaborative thesis writing with Quarto.
:::
```

**图、表、公式与引用**可这样写在 `article/method.qmd`。图片和文献键均来自 starter，标签用来自动编号与交叉引用：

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

标题层级、图表标签与 `@...` 引用都是 Quarto 通用语法。编号自动生成，不需要手动编辑“图 2.1”；本扩展按原 LaTeX 模板要求，把图注排在图下、表题排在表上。

新增文献写入 `references.bib`，正文使用 `[@文献键]`；参考文献页自动生成。**附录**写入 `article/appendix.qmd`：

```markdown
::: {.thesis-appendix title="附录 A 补充材料"}
这里写补充推导、数据或代码。
:::
```

**致谢**写入 `article/acknowledgements.qmd`：

```markdown
::: {.acknowledgements}
感谢在论文写作中给予帮助的老师和同学。
:::
```

普通正文按 include 顺序排列；摘要、附录和致谢由扩展放到固定位置。附录可有多个，本科实践和匿名模式会省略致谢。完成后回到根目录渲染 `index.qmd`，检查最终 PDF。

## 五、相关文档

- [参数参考](https://github.com/SeraphinaGlacia/ZUFE-Thesis-Quarto/blob/main/docs/options.md)：全部字段、上游参数映射及匿名规则。
- [写作示例](https://github.com/SeraphinaGlacia/ZUFE-Thesis-Quarto/blob/main/docs/writing.md)：分章、摘要、引用、附录和高级 LaTeX。
- [常见问题](https://github.com/SeraphinaGlacia/ZUFE-Thesis-Quarto/blob/main/docs/faq.md)：环境、日期、字体与参考文献排错。
- [验证记录](https://github.com/SeraphinaGlacia/ZUFE-Thesis-Quarto/blob/main/docs/validation.md)、[CI](https://github.com/SeraphinaGlacia/ZUFE-Thesis-Quarto/actions)、[Releases](https://github.com/SeraphinaGlacia/ZUFE-Thesis-Quarto/releases)。

新增代码使用 [AGPL-3.0](https://github.com/SeraphinaGlacia/ZUFE-Thesis-Quarto/blob/main/LICENSE)；上游模板保留 [MIT](https://github.com/SeraphinaGlacia/ZUFE-Thesis-Quarto/blob/main/_extensions/zufe-thesis/LICENSE.upstream)。
