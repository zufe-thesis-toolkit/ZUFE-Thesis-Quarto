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

选择 [Docker 环境](docs/docker.md)或按[依赖说明](docs/dependency.md)配置本机。Docker 负责准备渲染工具；以下命令在已安装 Quarto 的终端执行。

在空目录安装写作模板：

```sh
mkdir my-thesis
cd my-thesis
quarto use template https://github.com/SeraphinaGlacia/ZUFE-Thesis-Quarto/releases/latest/download/zufe-thesis.zip
```

已有论文项目可用 `quarto add` 安装同一 ZIP，再设置 `format: zufe-thesis-pdf`。默认分支开发版可将 ZIP 地址换成 `SeraphinaGlacia/ZUFE-Thesis-Quarto`。

| 文件 | 修改内容 |
| --- | --- |
| [`index.qmd`](index.qmd) | 封面信息、摘要关键词、章节引入顺序 |
| [`article/`](article/) | 摘要、正文、结论、附录和致谢 |
| [`references.bib`](references.bib) | 文献条目，正文用 `[@文献键]` 引用 |
| [`assets/`](assets/) | 图片等素材 |

参数见[参数参考](docs/options.md)，章节与图表写法见[写作指南](docs/writing.md)。

## 二、渲染

```sh
quarto render index.qmd --to zufe-thesis-pdf
```

输出 `_output/index.pdf`。定稿前检查封面、字体、目录、编号与跨页内容。

当前 `dev/docx-export` 开发分支还支持可编辑 Word；上述发行版安装命令不代表已包含此功能：

```sh
quarto render index.qmd --to zufe-thesis-docx
```

输出 `_output/index.docx`。首次打开后等待 Word 完成分页，再更新整个目录。字体要求、支持范围及与 PDF 的差异见 [Word 导出](docs/docx.md)。

## 三、文档

- [Docker 使用](docs/docker.md) · [本机依赖与字体](docs/dependency.md)
- [参数参考](docs/options.md) · [写作指南](docs/writing.md)
- [Word 导出](docs/docx.md) · [开发与验收](CONTRIBUTING.md)

新增代码使用 [AGPL-3.0](LICENSE)；上游模板保留 [MIT](_extensions/zufe-thesis/LICENSE.upstream)，引用样式保留 [CSL 署名](_extensions/zufe-thesis/CSL-NOTICE.md)。
