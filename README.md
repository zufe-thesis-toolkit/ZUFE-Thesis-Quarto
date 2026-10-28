# ZUFE-Thesis-Quarto

用 Quarto Markdown 撰写浙江财经大学论文，沿用 [ZUFE-Thesis v1.2.1](https://github.com/sqsssq/ZUFE-Thesis/tree/v1.2.1) 的 LaTeX 排版生成 PDF。正文、摘要、附录、致谢写在 QMD 中，封面信息用 YAML 配置，参考文献使用 BibTeX。

当前为 v0.1.0 开发版，尚未发布。

## 快速开始

安装 [Quarto](https://quarto.org/docs/get-started/) **1.10.18+**（macOS 可用 `brew install --cask quarto`）。已有 TeX Live/MacTeX 可继续使用；没有 TeX 时先安装：

```sh
quarto install tinytex
quarto check
```

发布后，在新的空目录初始化并渲染：

```sh
quarto use template SeraphinaGlacia/ZUFE-Thesis-Quarto@v0.1.0
quarto render index.qmd --to zufe-thesis-pdf
```

修改 `index.qmd` 的论文信息和 `article/` 下的章节；图片等素材放在 `assets/`，PDF 输出到 `_output/`。

发布后，已有项目可只安装格式：

```sh
quarto add SeraphinaGlacia/ZUFE-Thesis-Quarto@v0.1.0
```

随后设置 `format: zufe-thesis-pdf`。PDF 使用 XeLaTeX、Biber；首次渲染可能联网补齐 TeX 宏包。扩展安装不会自动安装 TeX。

## 论文模式

以下选项放在 `zufe-thesis:` 下：

| 用途 | `degree` | `report-style` |
| --- | --- | --- |
| 本科毕业论文 | `bachelor` | `0`（默认） |
| 本科专业实践 1 | `bachelor` | `1` |
| 本科专业实践 2 | `bachelor` | `2` |
| 硕士论文 | `master` | 无需设置 |
| 博士占位模板 | `doctor` | 无需设置 |

各模式均可设置 `anonymous: true`，清理封面身份与 PDF 元数据，并省略声明、扉页、致谢和封底；正文与图片仍需自行检查。

**博士页面沿用上游硕士占位资源，仅替换学位称谓。** 本扩展只适配 PDF，最终提交格式仍以所在院系要求为准。

## 文档

- [参数参考](https://github.com/SeraphinaGlacia/ZUFE-Thesis-Quarto/blob/main/docs/options.md)：全部字段、上游参数映射及匿名规则。
- [写作示例](https://github.com/SeraphinaGlacia/ZUFE-Thesis-Quarto/blob/main/docs/writing.md)：分章、摘要、引用、附录和高级 LaTeX。
- [常见问题](https://github.com/SeraphinaGlacia/ZUFE-Thesis-Quarto/blob/main/docs/faq.md)：环境、日期、字体与参考文献排错。
- [验证记录](https://github.com/SeraphinaGlacia/ZUFE-Thesis-Quarto/blob/main/docs/validation.md)、[CI](https://github.com/SeraphinaGlacia/ZUFE-Thesis-Quarto/actions)、[Releases](https://github.com/SeraphinaGlacia/ZUFE-Thesis-Quarto/releases)。

新增代码使用 [AGPL-3.0](https://github.com/SeraphinaGlacia/ZUFE-Thesis-Quarto/blob/main/LICENSE)；上游模板保留 [MIT](https://github.com/SeraphinaGlacia/ZUFE-Thesis-Quarto/blob/main/_extensions/zufe-thesis/LICENSE.upstream)。字体另见 [LICENSE.fonts](https://github.com/SeraphinaGlacia/ZUFE-Thesis-Quarto/blob/main/_extensions/zufe-thesis/LICENSE.fonts)。
