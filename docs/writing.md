# 写作示例

PDF 与 Word 共用 QMD 正文、[`zufe-thesis` 参数](options.md)和特殊内容块。标题、图表、引用和代码单元使用 Quarto 语法。导出前请留意 [Word 转换范围](docx.md#一支持内容)。

## 一、分章与引用

### 1.1 引入章节

从项目根目录渲染 `index.qmd`。在 YAML 后按阅读顺序引入各章，无需在章节文件中重复填写 YAML。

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
> 两字章名可写成 `# 引&nbsp;&nbsp;&nbsp;&nbsp;言`，保留四个不换行空格。普通空格可能合并，LaTeX 的 `~~~~` 不适用于 Markdown 标题。硕博论文使用[长标题换行](options.md#23-日期与长标题)时，检查封面和中英文扉页上的题目、日期是否同页。

## 二、入口改名、移动与 Git

### 2.1 调整项目路径

将入口改为 `papers/thesis.qmd` 时，更新 `_quarto.yml` 中的 `project.render`，保留其余格式设置。同步调整章节、图片和文献的相对路径。

```yaml
project:
  type: default
  render: [papers/thesis.qmd]
  output-dir: _output
```

### 2.2 忽略生成文件

模板的 `.gitignore` 已覆盖根目录中 `index.qmd` 的生成文件。入口改名或移动后，在项目根目录的 `.gitignore` 追加对应路径。

```gitignore
/papers/thesis.tex
/papers/thesis.pdf
/papers/thesis.docx
/papers/thesis_files/
```

- 若入口是 `thesis.qmd`，去掉 `papers/`。若是 `papers/index.qmd`，将 `thesis` 换成 `index`。
- 模板忽略 `_output/` 及渲染时复制的排版资源，保留 `_extensions/` 内的源码。避免用 `*.tex`、`*.pdf` 隐藏手写源码和参考素材。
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

图注在图下，表题在表上。PDF 插图默认使用 `fig-pos: htbp`，可排在当前位置、页顶、页底或独立图页。单图设置优先，如 `{#fig-workflow fig-pos="b"}` 指定页底，`fig-pos="H"` 要求就地排版，空间不足时仍会换页。

独立公式前后各留一个空行。PDF 自动平衡上下间距并保留下段首行缩进，无需额外空段或 `\vspace`。

### 3.3 参考文献

将 `bibliography` 指向 [`references.bib`](../references.bib)，在正文中用 `[@knuth1984]` [引用文献](https://quarto.glacia.fun/guide.html#guide-bib)。`nocite: '@*'` 可列出全部条目。

PDF 使用 BibLaTeX/Biber，Word 使用 CSL。两者均按 GB/T 7714—2015 在正文和结论后生成参考文献表，无需再写 `\printbibliography`。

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

## 六、代码与原生 LaTeX

### 6.1 代码块

普通代码块只标注 `python`、`java`、`cpp` 或 `c++` 时，PDF 自动应用相应的 `listings` 样式。

````markdown
```python
values = [2, 3, 4]
mean = sum(values) / len(values)
print(mean)
```
````

其他语言或带标识、属性、附加类的代码块沿用 Quarto 默认行为。`{python}` 和 `{r}` 计算单元按 Quarto 规则执行，运行环境由论文项目管理。

### 6.2 原生 LaTeX

复杂算法、手工表格与 LaTeX 命令可放入原生代码块。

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

局部字体命令 `\mystsong`、`\mystkaiti`、`\xihei`、`\lishu` 用 `{...}` 分组，避免影响后文。具体写法见[示例附录](../article/appendix.qmd)。

## 七、渲染失败时

使用扩展格式渲染时自动检查，无需另装脚本。以下提示表示找不到图片引用的目标。

```text
[ZUFE-REFERENCE] PDF | index.qmd
  问题  unresolved reference @fig-gone. Check the label and its visibility in this format.
  修复  请搜索此引用，补齐对应的 {#标识} 或改正拼写，并检查该对象在当前格式下是否可见。
```

首行标明错误码、输出格式和入口文件。在入口及各章中搜索对应标识或字段，修正后重跑原命令。语法、宏包或 LaTeX 错误可能只有原生提示。

> [!WARNING]
> 用脚本或 Agent 导出时，保留标准错误输出，避免使用 `--quiet`。退出码非零时停止提交或分发。磁盘上可能仍有上次成品或本次中间文件。

定稿前完整渲染，检查目录、编号、缺字、分页和引用。匿名稿另查正文、插图和文档属性。
