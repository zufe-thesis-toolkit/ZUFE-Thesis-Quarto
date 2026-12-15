# 写作示例

PDF 与 Word 共用 QMD 正文、[`zufe-thesis` 参数](options.md)和特殊内容块。标题、图表、引用和代码单元使用 Quarto 语法。导出前请留意 [Word 转换范围](docx.md#一支持内容)。

## 一、分章与引用

### 1.1 引入章节

在 `index.qmd` 的 YAML 后按阅读顺序引入各章。章节文件无需重复填写 YAML。

```markdown
{{< include article/introduction.qmd >}}
{{< include article/method.qmd >}}
```

`article/` 是模板的示例目录，可自定文件名和拆分方式。图片等资源路径以入口文档为准。摘要、结论、附录和致谢按[固定页序](options.md#三特殊内容块与页序)排版。

### 1.2 标题层级

| 写法 | 排版 |
| --- | --- |
| `#`、`##`、`###` | 章、节、小节，默认编号并收入目录 |
| `####` | 独占一行 |
| `#####`、`######` | 与后文接排，六级标题缩进两字 |

`.unnumbered` 取消编号，`.unlisted` 从目录排除该标题。在 Word 中，五、六级标题含链接、脚注或图片，或后接列表、表格、高公式时，可能独立成段。

> [!NOTE]
> 使用四至六级标题时，每种输出格式会提示一次 `[ZUFE-HEADING-DEPTH]`，列出总数与首处标题，渲染继续。引用这些标题时，PDF 可能显示最近的上级编号，Word 可能显示完整层级编号。要让两者一致，可写 `[小节名称](#sec-example)`，或只对前三层使用 `@sec-...`。

> [!TIP]
> 两字章名直接写 `# 引言`，正文和目录自动空一字。小节、较长章名和已有间距保持原样。硕博论文使用[长标题换行](options.md#23-日期与长标题)时，检查封面和中英文扉页上的题目、日期是否同页。

### 1.3 保存后预览

在本机或开发容器的项目根目录运行 `quarto run preview/live.ts`，打开终端中的完整链接。保持终端运行，保存任一章节即可查看变化。按 `Ctrl+C` 停止。

- **快速更新**适用于能定位的正文和单行编号公式。修改标题、引用、复杂公式或多处内容时，Quarto 会重新解析全文。
- **正式导出**另开终端运行 `quarto render index.qmd`。网页预览跳过计算单元和独立评阅表，保留已有成品。
- **找不到脚本**时，检查项目根目录是否有 `preview/`。用 `quarto add` 安装的项目需从同版模板复制整个目录。

## 二、入口改名、移动与 Git

### 2.1 调整项目路径

预览脚本只接受项目根目录中的入口。改名后运行 `quarto run preview/live.ts thesis.qmd`。章节可放在 `article/` 等子目录。预览跳过隐藏目录、符号链接和根目录的 `docs/`、`tests/`、`scripts/` 等开发目录。

只需正式导出时，可将入口移到 `papers/thesis.qmd`。更新 `_quarto.yml` 中的 `project.render`，保留其余格式设置。同步调整章节、图片和文献的相对路径。

```yaml
project:
  type: default
  render: [papers/thesis.qmd]
  output-dir: _output
```

### 2.2 忽略生成文件

模板的 `.gitignore` 已覆盖根目录中 `index.qmd` 的生成文件。入口改名或移动后，在项目根目录的 `.gitignore` 追加对应路径。

```gitignore
/papers/thesis.typ
/papers/thesis.pdf
/papers/thesis.docx
/papers/thesis_files/
```

- 若入口是 `thesis.qmd`，去掉 `papers/`。若是 `papers/index.qmd`，将 `thesis` 换成 `index`。
- `.typ` 中间文件仅在设置 `keep-typ: true` 时保留。避免用 `*.typ`、`*.pdf` 隐藏源码和参考素材。
- `quarto add` 不修改项目根目录的 `.gitignore`，已有项目需自行维护规则。

## 三、图表与文献引用

### 3.1 编号和交叉引用

```markdown
![研究框架](assets/workflow.pdf){#fig-workflow width=80%}

研究框架见 @fig-workflow。

| 变量 | 含义 |
| --- | --- |
| Innovation | 创新产出 |

: 变量定义 {#tbl-variables}

$$
y = \alpha + \beta x + \varepsilon
$$ {#eq-model}

变量和模型见 @tbl-variables、@eq-model。相关研究见 [@knuth1984]。
```

章节、图、表和公式的标识在全文中须唯一。复制[图表示例](https://quarto.glacia.fun/docs.html#sec-writing)时，同时修改 `{#fig-workflow}` 和 `@fig-workflow`。标识重复或引用目标不存在会中止导出。

### 3.2 图片和公式位置

PDF 图注在下，表题在上。普通表格使用三线表，`:---` 左对齐，`---:` 右对齐。插图默认随文排版，空间不足时换页。单图可用 `fig-pos="b"` 指定页底、`"t"` 指定页顶、`"H"` 就地排版。

独立公式前后各留一个空行。提示 `ZUFE-MATH-WIDTH` 时，用 `aligned` 分行，`&` 标记对齐点。

### 3.3 参考文献

将 `bibliography` 指向 [`references.bib`](../references.bib)，在正文中用 `[@knuth1984]` [引用文献](https://quarto.glacia.fun/guide.html#guide-bib)。`nocite: '@*'` 可列出全部条目。

PDF 由 Typst 处理文献，Word 使用 Citeproc。两者均按 GB/T 7714—2015 在正文和结论后生成参考文献表。

## 四、结论

在 [`article/conclusion.qmd`](../article/conclusion.qmd) 中写一个结论块，由 `index.qmd` 引入。无论引入位置如何，结论都排在正文之后、参考文献之前。没有结论时可省略。

```markdown
::: {.thesis-conclusion}
这里总结研究结果、创新点与展望。
:::
```

结论另起一页，不加章号，进入目录。默认标题为“结论”，字间留四个不换行空格。用 `title` 自定义标题，无需再写 `# 结论`。小节用 `##`，按 1、2……编号，尽量避免更深层级。

## 五、摘要、附录与致谢

各块可分别保存在章节文件中，由 `index.qmd` 引入。

```markdown
::: {.abstract-cn}
这里写中文摘要。
:::

::: {.abstract-en}
Write the English abstract here.
:::

::: {.thesis-appendix title="补充推导"}
这里写附录内容。下一级标题使用 ##。
:::

::: {.acknowledgements}
这里写致谢。
:::
```

- 中英文摘要各限一个，无需另写标题。关键词在 YAML 中填写。
- 附录按引入顺序排在参考文献后，自动编号为 A 至 Z。`title` 只写名称。各附录内的图、表、公式从 A1、B1 等重新编号，仍用 `@fig-…`、`@tbl-…`、`@eq-…` 引用。无需手写 `\appendix` 或页码命令。
- 致谢最多一个。默认标题字间留四个不换行空格，设置 `title="致谢"` 可取消字间空格。

> [!CAUTION]
> 请用 `.acknowledgements` 标记致谢。普通的“致谢”标题无法确保[匿名稿](options.md#四匿名输出)自动省略其内容。

## 六、代码与旧稿

### 6.1 代码块

用 `python`、`java`、`cpp` 或 `c++` 标记代码围栏，PDF 会保留语法配色、边框和行号。

````markdown
```python
values = [2, 3, 4]
mean = sum(values) / len(values)
print(mean)
```
````

`{python}` 和 `{r}` 是计算单元，正式导出时按项目配置执行。写作镜像不含 Python 或 R 执行环境，需自行准备。

### 6.2 旧稿与原生排版

从 2.x 升到 3.0 时，保留原项目，在新版模板的副本中迁移。

1. 复制 `index.qmd`、章节、插图和文献，合并 `_quarto.yml` 中的自定义设置。保留新版的 `_extensions/`、`preview/` 和容器配置。
2. 重新[构建容器](docker.md)或核对[本机字体](dependency.md#22-本机字体)。若字体在旧扩展目录中，先备份再迁入新版。
3. 沿用原命令导出 PDF 和 Word，核对封面、目录、公式和分页。

[示例附录](../article/appendix.qmd)中的 `breakablealgorithm`、`lstlisting`、`\lstinputlisting` 及分组字体命令仍可用。

````markdown
```{=latex}
\begin{breakablealgorithm}
\caption{示例算法}
\begin{algorithmic}[1]
\State 初始化参数
\State 返回结果
\end{algorithmic}
\end{breakablealgorithm}
```
````

自定义宏包、`.tex` 导言区和更改文档类的 `classoption` 依赖 LaTeX。此类旧稿可继续用 [v2.2.0](https://github.com/zufe-thesis-toolkit/ZUFE-Thesis-Quarto/releases/tag/v2.2.0)，在副本中逐项迁移。PDF 专用内容用 `{=typst}`，需要 Word 时另用 `.content-visible when-format="docx"` 提供对应内容。

## 七、渲染失败时

使用扩展格式渲染时自动检查，无需另装脚本。以下提示表示找不到图片引用的目标。

```text
[ZUFE-REFERENCE] PDF | index.qmd
  问题  unresolved reference @fig-gone. Check the label and its visibility in this format.
  修复  请搜索此引用，补齐对应的 {#标识} 或改正拼写，并检查该对象在当前格式下是否可见。
```

首行标明错误码、输出格式和入口文件。在入口及各章中搜索对应标识或字段，修正后重跑原命令。`ZUFE-PDF-RAW` 和 `ZUFE-PDF-MATH` 分别提示无法转换的原生内容和公式。

> [!WARNING]
> 用脚本或 Agent 导出时，保留标准错误输出，避免使用 `--quiet`。退出码非零时停止提交或分发。磁盘上可能仍有上次成品或本次中间文件。

定稿前完整渲染，检查目录、编号、缺字、分页和引用。匿名稿另查正文、插图和文档属性。
