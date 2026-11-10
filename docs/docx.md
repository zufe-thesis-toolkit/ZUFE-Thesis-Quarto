# Word 导出

```sh
quarto render index.qmd --to zufe-thesis-docx
```

模板项目输出 `_output/index.docx`；普通独立文档默认输出到入口文件旁。
请使用完整格式名 `zufe-thesis-docx`，通用的 `--to docx` 不加载本扩展的论文编排。
现有 PDF 命令及默认输出格式保持不变。

## 一、首次打开

1. 用 Microsoft Word 打开 DOCX。出现更新域提示时选择“是”。
2. 等待 Word 完成分页（可打开打印预览确认），再右键目录，选择“更新域 → 更新整个目录”。首次打开时的自动更新可能早于分页完成；若多章都显示第 1 页，应在分页完成后再更新一次。
3. 检查封面、摘要、目录、正文、文献与附录后保存。老师可以直接使用修订、批注和常规文字编辑。

文件包含原生 TOC、PAGE 和页眉属性域。导出时没有 Word 的分页结果，目录保留章节链接，页码留待 Word 计算；不会直接套用另一份 PDF 的页码。以后若调整篇幅，可右键目录更新域。某些兼容软件或无界面转换器不会自动刷新目录和页眉。

## 二、环境和字体

导出需要 Quarto 1.10.18+。普通文字、表格、公式导出不需要安装 TeX、Python 或 Microsoft Word。
源稿含 PDF 插图时，需要 Poppler 的 `pdftoppm`；现有 Docker 镜像已包含它。PDF 插图按原稿使用的第一页转为 300 dpi 图片，图片中的内容可见，但不会变为可编辑文字。

Word 排版需要打开文件的电脑安装宋体 SimSun、黑体 SimHei、楷体 KaiTi、仿宋 FangSong、隶书 LiSu 和 Times New Roman。数学公式使用 Word 的 Cambria Math；代码块与行内代码分别指定 `Latin Modern Mono 9 Regular` 和 `Latin Modern Mono 12 Regular`，并声明等宽替代字体 Courier New。缺字体会发生替换，可能改变换行和分页。字体放在项目或 Docker 里不会自动让桌面 Word 找到它；按实际许可在本机准备字体，安装后重启 Word。DOCX 和扩展包不嵌入指定字体。

Docker 命令见 [Docker 使用](docker.md#二命令行)。

已用现有基础镜像在 `--network none`、未挂载项目私有字体的条件下成功导出公式边界夹具。镜像内已有 Quarto/Pandoc 和 Poppler，静态 QMD 导出 DOCX 不需要再加入 Word 或 LibreOffice，也不需要为这项功能重建镜像。Docker 只负责生成文件；桌面 Word 的字体和分页仍取决于打开文件的电脑。

这里的“静态”指正文、公式、表格、已有插图等内容。稿件若含需要执行的代码单元，还需要相应的执行器、依赖包和数据；当前镜像虽然包含 Python，但没有预装 R 和 Jupyter，不能保证任意计算型 QMD 直接运行。用户在主机采用 Docker 路线时需要可用的 Docker 环境；采用原生路线时需要上述 Quarto 和按内容选择的依赖。

## 三、转换范围

| 源稿内容 | Word 实现 |
| --- | --- |
| 封面、声明、双语摘要、结论、文献、附录、致谢 | 原生段落、样式、表格、分节与分页；复用现有元数据和特殊内容块 |
| 章、节、小节、目录 | 标题层级与可更新目录；前置罗马页码、正文重新从 1 开始 |
| 图片、表格、脚注 | 嵌入图片、可编辑三线表、原生脚注；图注在下、表题在上 |
| 数学公式 | 可编辑 OMML；显示公式与右侧编号分开；附录编号单独处理 |
| 文献、交叉引用 | 本地 CSL 排版，保留跳转链接和渲染时生成的编号 |
| 当前模板中的 LaTeX 算法和 listings | 可编辑步骤、数学对象、行号、缩进、代码文字和边框 |
| 局部宋体、黑体、楷体、仿宋、隶书命令 | 对应 Word 字符样式 |

`anonymous`、`degree`、`report-style` 和摘要等内容继续使用原参数。
`zufe-thesis.docx-toc: false` 可以省略 Word 目录；`toc-depth` 控制层级。不要用 `toc: true`，以免 Pandoc 把目录插到封面前。

## 四、版式与编辑边界

这是开发中的导出功能，按现有 PDF 的章节分布、纸张、边距、字号、字体和段落规则重建 Word。当前以本科毕业论文示例进行逐页校准；硕博和实践模式有内容及页序检查，尚未完成各模式的逐页格式验收。学校最终提交要求仍需按对应院系的规范核对。

当前视觉校准使用 macOS 的 Microsoft Word 16.107；Windows Word 和 WPS 尚未做逐页验收。LibreOffice 能打开和渲染，但本次检查发现其表格居中、代码字体替换和中西文间距与 Word 不同，不能用它的预览代替 Word 排版结果。

Word 和 XeLaTeX 使用不同的断行、浮动图表和数学排版机制，不能保证所有稿件每一页、每一个字的位置相同。正文和公式保持可编辑，因此不采用把整页 PDF 截图塞进 Word 的方式。CSL 与 BibLaTeX 的少数标点、连续引用压缩和条目类型输出也可能不同；样式来源与改动见 [CSL 署名](../_extensions/zufe-thesis/CSL-NOTICE.md)。

目录和页码是可更新域；图表、章节、算法等编号由 Quarto 在导出时生成。在 Word 内新增或删除章节、图表后，单独更新目录不会重新计算全部对象编号。建议将结构修改同步回 QMD，再导出；直接在 Word 的修订也不会自动回写 QMD。

LaTeX 本身不原生导出 Word。本项目由 Quarto/Pandoc 将同一源稿分别交给 LaTeX 模板和 Word 样式处理，PDF 能渲染的内容不代表 Word 也支持。

当前示例中的所有内容都有转换路径，但任意自定义 LaTeX 宏、TikZ、复杂宏包环境并不等于都可转换。识别不了的 raw 内容、不能生成原生 Word 数学对象的公式会报出片段，避免静默遗漏或把 TeX 源码当作公式。比如 `\cancelto{0}{x}` 在 PDF 中可用 `cancel` 宏包实现，但当前 Word 转换器不支持。可为这类内容提供等价 Word 版本：

````markdown
::: {.content-visible when-format=pdf}
```{=latex}
% 仅供 PDF 使用的自定义环境
```
:::

::: {.content-visible when-format=docx}
这里放相同内容的 Markdown、表格、公式或图片版本。
:::
````

实现与验收依据见 [PDF 结构与 Word 对应表](docx-layout.md)；历史 Word 手册的差异和采用范围见 [上游 Word 参照记录](docx-upstream.md)。
