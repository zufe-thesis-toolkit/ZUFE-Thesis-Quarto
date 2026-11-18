# Word 导出

```sh
quarto render index.qmd --to zufe-thesis-docx
```

模板项目输出 `_output/index.docx`，默认在文末附上可编辑的评阅表。设置 `review-form: separate` 可得到独立的 `_output/index-review.docx`，设为 `none` 可省略评阅表。Docker 命令见 [Docker 使用](docker.md#二命令行)。

## 一、支持内容

沿用 QMD 正文与 YAML 参数，生成封面、声明、双语摘要、目录、正文、结论、参考文献、附录和致谢。

表格、公式、脚注及示例中的算法和代码保持可编辑，插图作为图片保留；支持 Word 修订和批注，修改不会自动回写 QMD。

版式参照 PDF 模板，但断行和分页可能不同。自定义 LaTeX 宏不保证支持，无法转换时会明确报错。

## 二、环境要求

| 用途 | 要求 |
| --- | --- |
| 导出 | Quarto 1.10.18+；含 PDF 插图时另需 Poppler 的 `pdftoppm`。现有 Docker 已包含这些依赖 |
| 执行代码单元 | 对应的 Python / R 执行器、依赖包和数据 |
| 打开与编辑 | Microsoft Word、[模板字体](dependency.md#二字体与许可)、Cambria Math；代码使用 Latin Modern Mono 9 / 12 Regular |

静态稿件导出无需安装 TeX、Python 或 Word。Docker 中的字体不会自动安装到桌面电脑，缺字体会影响排版。

首次打开后，等待 Word 完成分页，再右键目录选择“更新域 → 更新整个目录”。

目录按导出时的标题生成。直接在 Word 新增或改名章节时，需同步编辑目录项（TC 域），或修改 QMD 后重新导出。
