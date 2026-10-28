# ZUFE-Thesis-Quarto

用 Quarto Markdown 撰写浙江财经大学论文，使用 [ZUFE-Thesis](https://github.com/sqsssq/ZUFE-Thesis/tree/v1.2.1) 的 LaTeX 排版生成 PDF。

正文、摘要、附录和致谢都可以写在 `.qmd` 中；封面信息集中在 YAML，参考文献使用 `.bib`。扩展保留原模板的本科毕业论文、本科专业实践 1/2、硕士及博士入口，并提供匿名输出。

**博士入口沿用上游以硕士页面为基础的占位实现，仅替换学位称谓，不能据此认定已符合独立的博士论文规范。** 本项目适配固定的上游 v1.2.1，不代表学校对论文内容或最终格式的审核。

## 快速开始

### 1. 准备环境

安装 [Quarto](https://quarto.org/docs/get-started/) **1.10.18 或更新版本**。macOS 用户可以通过 Homebrew 安装：

```sh
brew install --cask quarto
```

Windows、Linux 按 Quarto 官方安装页选择对应安装包。已有 TeX Live 或 MacTeX 可以继续使用；尚未安装 TeX 时运行一次：

```sh
quarto install tinytex
quarto check
```

PDF 使用 XeLaTeX 和 Biber。TinyTeX/TeX Live 缺少的宏包由 Quarto 在渲染时按需安装，首次渲染需要联网。扩展自带上游的三种中文字体；安装扩展不会自动安装整个 TeX 环境。详见 [环境与常见问题](docs/faq.md)。

### 2. 创建论文

在一个新的空目录中运行：

```sh
quarto use template SeraphinaGlacia/ZUFE-Thesis-Quarto@v0.1.0
quarto render index.qmd --to zufe-thesis-pdf
```

starter 的生成文件位于 `_output/`；正文文件在 `article/`，图片等素材在 `assets/`。

在已有 Quarto 项目中，只安装格式：

```sh
quarto add SeraphinaGlacia/ZUFE-Thesis-Quarto@v0.1.0
```

然后在项目配置或文档 YAML 中选择 `format: zufe-thesis-pdf`。上面的固定 tag 对应一个版本；升级时先提交自己的论文改动，再安装新 tag 并重新检查 PDF。

### 3. 填写信息与正文

封面、模式、关键词集中配置；正文用标准 Quarto 语法。最小配置如下：

```yaml
title: "数字金融与企业创新"
author: "张同学"
date: "2026-06-01"
date-format: "YYYY年M月"
bibliography: references.bib
format: zufe-thesis-pdf
zufe-thesis:
  degree: bachelor
  report-style: 0
  title-en: "Digital Finance and Corporate Innovation"
  department: "金融学院"
  major: "金融学"
  student-id: "202200000001"
  supervisor: "李老师"
  class: "金融学2201"
  date-en: "June 2026"
  keywords-cn: [数字金融, 企业创新, 融资约束]
  keywords-en: [Digital finance, Corporate innovation, Financing constraints]
```

`index.qmd` 用 `{{< include article/文件名.qmd >}}` 组织各章，便于多人通过 Git 协作。每章的 `# 标题` 对应论文的章，`## 标题` 对应节。摘要、附录和致谢的写法见 [写作指南](docs/writing.md)，全部字段见 [参数参考](docs/options.md)。

## 选择论文模式

| 用途 | `degree` | `report-style` |
| --- | --- | --- |
| 本科毕业论文 | `bachelor` | `0`，默认值 |
| 本科专业实践 1 | `bachelor` | `1` |
| 本科专业实践 2 | `bachelor` | `2` |
| 硕士论文 | `master` | 无需设置 |
| 博士占位模板 | `doctor` | 无需设置 |

各模式都可设置 `anonymous: true`。匿名输出清空封面身份字段，省略声明、扉页、封底和致谢，并移除 PDF 作者及模板来源信息。它不会自动改写正文、图片或参考文献中的身份线索；交付前仍需检查最终 PDF。详见 [匿名输出说明](docs/options.md#匿名输出)。

## 文档与来源

- [参数参考](docs/options.md)：全部公开选项、默认值和模式规则。
- [写作指南](docs/writing.md)：分章、双语摘要、图表公式、引用、附录、代码及 raw LaTeX。
- [上游功能映射](docs/upstream-compatibility.md)：原 LaTeX 参数对应关系与有意差异。
- [字体、许可与来源](docs/fonts-and-licenses.md)：捆绑字体、系统字体回退及第三方归属。
- [常见问题](docs/faq.md)：安装、渲染、参考文献与升级排错。
- [更新记录](CHANGELOG.md)、[GitHub Actions](https://github.com/SeraphinaGlacia/ZUFE-Thesis-Quarto/actions)、[Releases](https://github.com/SeraphinaGlacia/ZUFE-Thesis-Quarto/releases)。具体平台与版本的验证结果以对应提交的 CI 和发布记录为准。

扩展以 PDF 为交付格式；HTML、Word、Typst 不属于本版的学校排版适配范围。它与面向 Word/LaTeX 转换的 [ZUFE-Thesis-Skill](https://github.com/SeraphinaGlacia/ZUFE-Thesis-Skill) 是独立项目。

本项目新增代码使用 [AGPL-3.0](LICENSE)。上游 LaTeX 模板保留其 MIT 许可与作者署名；字体和校徽等第三方素材不因随扩展分发而改用 AGPL，详见 [第三方说明](docs/fonts-and-licenses.md)。
