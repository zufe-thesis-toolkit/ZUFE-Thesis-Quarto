# Word 导出

```sh
quarto render index.qmd --to zufe-thesis-docx
```

模板项目输出 `_output/index.docx`，独立文档输出到入口旁。必须使用完整格式名；通用 `--to docx` 不加载论文编排。Docker 命令见 [Docker 使用](docker.md#二命令行)。

## 一、打开与编辑

用 Microsoft Word 打开，允许更新域；等待分页完成（可打开打印预览确认），再右键目录选择“更新域 → 更新整个目录”，检查后保存。首次自动更新可能早于分页，导致多个章节都显示第 1 页，此时需重新更新。

正文支持修订、批注和编辑。目录与页码由 Word 计算；章节、图表、算法等编号在导出时生成。结构变化应同步回 QMD 再导出，Word 修改不会自动回写源稿。

## 二、环境

| 用途 | 依赖 |
| --- | --- |
| 生成静态 DOCX | Quarto 1.10.18+（自带 Pandoc），无需 TeX、Python 或 Word |
| 源稿含 PDF 插图 | Poppler 的 `pdftoppm`；取第一页转为 300 dpi 图片 |
| 执行代码单元 | 对应的 Python / R 执行器、依赖包和数据 |
| 查看、编辑与分页 | Microsoft Word 及下列字体 |

现有 Docker 已包含静态导出依赖，无需为 DOCX 添加 Word、LibreOffice 或重建基础镜像；计算单元需自行准备依赖，镜像未预装 R、Jupyter。

打开 DOCX 的电脑需安装宋体 SimSun、黑体 SimHei、楷体 KaiTi、仿宋 FangSong、隶书 LiSu、Times New Roman；公式使用 Cambria Math，代码使用 Latin Modern Mono 9 / 12 Regular（替代字体 Courier New）。缺字体会影响换行与分页。项目或 Docker 内的字体不会自动安装到桌面系统，DOCX 也不嵌入字体；按许可安装后重启 Word。

## 三、支持范围

| 内容 | Word 实现 |
| --- | --- |
| 封面、声明、摘要、正文、结论、文献、附录、致谢 | 共用原有参数和内容块，生成原生段落、样式、分节与页码 |
| 标题、目录、图表、脚注 | 标题层级、可更新目录、嵌入图片、可编辑三线表、原生脚注 |
| 公式、编号、引用 | 可编辑 OMML 数学对象、独立右侧编号、交叉引用链接；文献使用本地 CSL |
| 示例中的 LaTeX 算法、listings、局部字体命令 | 可编辑步骤、代码、行号、边框及字符样式 |

目录开关使用 `zufe-thesis.docx-toc`，层级使用 `toc-depth`；不要设 `toc: true`，以免额外目录出现在封面前。其他选项见[参数参考](options.md)。

无法转换的 raw 内容或公式会明确报错，避免静默遗漏。任意 LaTeX 宏、TikZ、复杂环境不保证支持；可用条件内容提供等价 Word 版本：

````markdown
::: {.content-visible when-format=pdf}
```{=latex}
% PDF 专用内容
```
:::

::: {.content-visible when-format=docx}
对应的 Markdown、表格、公式或图片。
:::
````

## 四、版式边界

DOCX 按当前 PDF 的章节、纸张、边距、字体和间距重建，不直接套用存在差异的上游历史 Word 手册。LaTeX 不原生导出 Word；两条渲染路径的断行、数学排版、浮动图表和引用标点可能不同，不能保证任意稿件逐页一致。

本科示例已用 macOS Word 16.107 逐页校准；硕博及实践模式仅完成结构检查，Windows Word、WPS 尚未逐页验收。LibreOffice 的表格位置和字体替换也可能不同。正式提交仍需检查实际 Word 文件及院系要求；维护者验收步骤见 [CONTRIBUTING](../.github/CONTRIBUTING.md)。
