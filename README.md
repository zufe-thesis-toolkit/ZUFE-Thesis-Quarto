# ZUFE-Thesis-Quarto

用 Quarto Markdown 撰写浙江财经大学论文，基于 [ZUFE-Thesis](https://github.com/sqsssq/ZUFE-Thesis) 的 LaTeX 排版生成 PDF。

封面信息填 YAML，正文写 QMD，文献存 BibTeX，无需手写常规 LaTeX。

## 一、快速开始

本项目仅维护和验证 macOS；不提供 Windows、Linux 或 WSL 的支持承诺。

> [!NOTE]
> 这不代表其他平台一定无法使用，但用户需自行准备 XeLaTeX、TeX 宏包及配套的 BibLaTeX/Biber，并检查最终 PDF。

以下按推荐 macOS 工作流配置：[Quarto 1.10.18+](https://quarto.org/docs/get-started/) 负责渲染，BasicTeX/MacTeX 提供 TeX 引擎，Homebrew 提供 Biber，额外宏包装入用户目录。

先安装 [Homebrew](https://brew.sh/)，再安装缺少的基础软件；已有可用的 TeX Live 或 MacTeX，无论通过何种方式安装，都无需重复安装 BasicTeX：

```sh
brew install --cask quarto
brew install --cask basictex
brew install biber
```

首次安装 BasicTeX 后重新打开终端，确认环境可用：

```sh
quarto check
```

在空目录安装最新 Release 的写作模板：

```sh
mkdir my-thesis
cd my-thesis
quarto use template https://github.com/SeraphinaGlacia/ZUFE-Thesis-Quarto/releases/latest/download/zufe-thesis.zip
```

扩展附带适用于上述 macOS 方案的环境检查与宏包安装脚本。在首次渲染前手动运行：

```sh
bash _extensions/zufe-thesis/install-tex.sh
```

脚本按实际可找到的文件检查宏包，只把缺失的必要宏包补装到用户 `TEXMFHOME`（通常为 `~/Library/texmf`），再试编译中文、公式和参考文献，可重复运行。可选依赖只提示；加 `--check` 可检查并试编译而不安装。

基础软件由上面的命令手动安装，脚本用法见[常见问题](https://github.com/SeraphinaGlacia/ZUFE-Thesis-Quarto/blob/main/docs/faq.md#macos-环境检查与宏包补装)。

最后渲染 PDF：

```sh
quarto render index.qmd --to zufe-thesis-pdf
```

用 VS Code 打开整个文件夹：`index.qmd` 填信息，`article/` 写章节，`assets/` 放图片；输出是 `_output/index.pdf`。此格式默认使用 PATH 中的 TeX，关闭渲染时自动补包；采用推荐方案时，遇到缺包可重新运行脚本。

> [!NOTE]
>
> macOS 也可以使用完整 TeX Live、MacTeX 或 TinyTeX；BasicTeX 只是 TeX Live 的精简发行版。安装脚本只服务于上述推荐方案，其他方案可自行管理依赖、跳过脚本。
>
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

已有论文项目只安装扩展：

```sh
quarto add https://github.com/SeraphinaGlacia/ZUFE-Thesis-Quarto/releases/latest/download/zufe-thesis.zip
```

随后设置 `format: zufe-thesis-pdf`。需要固定版本以复现论文时，保存该 Release 的 ZIP，并改用本地路径安装。

## 二、参数设置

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

没有副标题时设 `subtitle-enabled: false`；自由中文日期可用 `date-cn`，摘要独立标题用 `abstract-title`，`provenance: false` 关闭模板来源元数据。`anonymous: true` 会替换封面身份信息、省略致谢和封底、关闭模板来源元数据；声明与扉页仍按学位类型输出。YAML 作者可以照常填写，匿名 PDF 不自动写入作者属性；正文、图片和自行设置的元数据仍需检查。全部选项见[参数参考](https://github.com/SeraphinaGlacia/ZUFE-Thesis-Quarto/blob/main/docs/options.md)。

博士页面仍沿用硕士占位资源，仅替换学位称谓。本扩展只适配 PDF，最终格式以所在院系要求为准。

## 三、最佳实践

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

## 四、相关文档

- [参数参考](https://github.com/SeraphinaGlacia/ZUFE-Thesis-Quarto/blob/main/docs/options.md)：配置字段、内容块及匿名规则。
- [写作示例](https://github.com/SeraphinaGlacia/ZUFE-Thesis-Quarto/blob/main/docs/writing.md)：分章、摘要、引用、附录和高级 LaTeX。
- [常见问题](https://github.com/SeraphinaGlacia/ZUFE-Thesis-Quarto/blob/main/docs/faq.md)：环境、日期、字体与参考文献排错。
- [CI](https://github.com/SeraphinaGlacia/ZUFE-Thesis-Quarto/actions)、[Releases](https://github.com/SeraphinaGlacia/ZUFE-Thesis-Quarto/releases)。

### 开发检查

维护扩展时，在本仓库根目录执行以下命令，与 CI 使用同一套完整检查。验收环境为 macOS、Quarto 1.10.18、uv 0.12.5、BasicTeX 和 Homebrew Biber；Python 3.12.13 由 uv 按需准备。

CI 会先通过 Apple 接口下载 CTeX 所需的可下载系统字体，避免无桌面会话的运行器停在字体下载提示上；这不改变扩展的字体选择规则。

```sh
bash scripts/check.sh
```

每次检查会新建临时空白用户宏包目录，运行依赖安装、模拟测试、匿名检查和全部 PDF 回归；不修改原有 TeX 宏包目录。结果保存在 `.work/checks/run.*/artifacts/`，包括 PDF、日志与耗时，临时环境在结束后清理。

开发分支可先在本机测试、提交并推送。普通 push 和草稿 PR 不运行完整 CI；创建正式 PR、草稿转为 Ready 或更新正式 PR 时运行，手动触发仍可用。合并后的 main 更新不重复运行。

新增代码使用 [AGPL-3.0](https://github.com/SeraphinaGlacia/ZUFE-Thesis-Quarto/blob/main/LICENSE)；上游模板保留 [MIT](https://github.com/SeraphinaGlacia/ZUFE-Thesis-Quarto/blob/main/_extensions/zufe-thesis/LICENSE.upstream)。
