# 写作示例

标题、图表、公式、引用、include 和代码单元使用标准 Quarto 语法。`zufe-thesis-pdf` 格式、`zufe-thesis:` 参数及下文的摘要／结论／附录／致谢内容块由本扩展提供。

## 分章与引用

从根目录渲染 `index.qmd`。各章放在 `article/`，不重复写 YAML；在入口按顺序引入：

```markdown
{{< include article/introduction.qmd >}}
{{< include article/method.qmd >}}
```

`#` / `##` / `###` 对应章 / 节 / 小节。用 `{#sec-method}` 标记章节、`@sec-method` 引用；`.unnumbered` 不编号，`.unlisted` 不进入目录。图片等资源路径按入口文档组织。

示例的 `# 引&nbsp;&nbsp;&nbsp;&nbsp;言` 在两字之间保留四个不换行空格，生成 LaTeX 的 `引~~~~言`。不要直接在 Markdown 标题中写 `~~~~`；普通空格也可能被合并。

硕博长标题可显式断行，但扉页留白仍为固定版式；标题过长时，完成日期可能被挤到下一页。定稿时检查封面及双语扉页，必要时缩短标题或调整断行。

### 入口改名、移动与 Git

默认根入口 `index.qmd` 的生成文件已由模板 `.gitignore` 保护。改名或移动入口时，请同步更新 `_quarto.yml` 的 `project.render`，并调整已有 include、图片和文献的相对路径。例如入口改为 `papers/thesis.qmd`：

```yaml
project:
  type: default
  render: [papers/thesis.qmd]
  output-dir: _output
```

保留项目其余格式配置，并建议在项目根 `.gitignore` 追加对应入口的精确路径：

```gitignore
/papers/thesis.tex
/papers/thesis.pdf
/papers/thesis_files/
```

- 根入口改为 `thesis.qmd` 时去掉上述 `papers/`；移为 `papers/index.qmd` 时将 `thesis` 换成 `index`。
- `_output/` 和各层级复制的 `zufe-quarto` 排版资源会被忽略，`_extensions/` 内的实际源码仍可提交。
- 不建议使用全局 `*.tex`、`*.pdf`，以免隐藏手写 LaTeX 或参考素材。
- `quarto add` 不会配置项目根 `.gitignore`，需按自己的入口和输出位置维护规则。

## 图表与文献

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

变量和模型见 @tbl-variables、@eq-model；文献使用 [@knuth1984]。
```

图注排在图下，表题排在表上。普通 QMD 插图默认使用 `fig-pos: htbp`：先尝试正文插入位置，版面不允许时可调整到页顶、页底或独立图页。单张图显式填写的 `fig-pos` 优先，例如 `{#fig-workflow fig-pos="b"}` 指定页底，`fig-pos="H"` 要求就地排版（当前页空间不足时仍可能换页）。

`bibliography` 指向 `.bib`。扩展使用 BibLaTeX/Biber、GB/T 7714—2015，在正文后生成参考文献；不要再写参考文献标题或重复调用 `\printbibliography`。`nocite: '@*'` 可列出全部条目。

## 结论

结论作为特殊内容块写在 `article/conclusion.qmd`，并由 `index.qmd` include。扩展会将其固定放在普通正文之后、参考文献之前，不受 include 位置影响；未提供时不输出。

```markdown
::: {.thesis-conclusion}
这里总结研究结果、创新点与展望。
:::
```

只允许一个结论块。标题默认“结论”（字间四个不换行空格），单独起页、不加章号、进入目录；可用 `title` 自定义。不要再添加 `# 结论`，以免重复标题。需要小节时用 `##`，编号为 1、2……；结论中尽量不使用更低层级标题。

## 摘要、附录与致谢

这些内容可分别保存在 QMD 文件，再由 `index.qmd` include。摘要不另写标题，关键词在 YAML 中配置。

```markdown
::: {.abstract-cn}
这里写中文摘要。
:::

::: {.abstract-en}
Write the English abstract here.
:::

::: {.thesis-appendix title="补充推导"}
这里写附录内容；下一级标题使用 ##。
:::

::: {.acknowledgements}
这里写致谢。
:::
```

附录可有多个，按出现顺序放在参考文献后，自动编号为 A、B……；`title` 只写名称，旧写法 `title="附录 A 补充推导"` 也兼容。附录内的图、表、公式分别从 A1、B1……重新编号，仍用 `@fig-…`、`@tbl-…`、`@eq-…` 引用。正文图、表、公式采用章内编号（如 1.1、2.1）。

摘要和致谢各只允许一个同类块。无需手写 `\appendix` 或页码命令。

默认致谢标题采用 `致~~~~谢` 的间距；显式填写 `title` 时按原文输出，例如 `title="致谢"` 不加字间空格。

## 代码与原生 LaTeX

普通代码围栏只标注 `python`、`java`、`cpp` 或 `c++`，不附加标识、属性或其他类时，会自动使用模板已有的 `Python`、`Java`、`C++` listings 样式：

````markdown
```python
values = [2, 3, 4]
mean = sum(values) / len(values)
print(mean)
```
````

其他语言、带标题或引用等额外设置的代码块保持 Quarto 原有行为。`{python}` / `{r}` 计算单元仍按 Quarto 规则执行，运行环境由论文项目管理。复杂算法、手工表格与 LaTeX 命令可放进 raw LaTeX：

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

扩展提供 `listings` 样式 `Python`、`Java`、`C++`，以及字体命令 `\mystsong`、`\mystkaiti`、`\xihei`、`\lishu`。具体写法见 [示例附录](../article/appendix.qmd)。局部字体命令用 `{...}` 分组，避免影响后文。

定稿前完整渲染，检查目录、编号、缺字、图表分页和引用；匿名稿额外检查正文、图片与 PDF 属性。
