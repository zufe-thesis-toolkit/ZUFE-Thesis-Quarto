# 写作示例

标题、图表、公式、引用、include 和代码单元使用标准 Quarto 语法。PDF 与 Word 共用 `zufe-thesis:` 参数及下文的摘要／结论／附录／致谢内容块；[Word 导出](docx.md)另有转换范围限制。

## 渲染失败时

通过 `quarto use template` 或 `quarto add` 安装后，使用本扩展格式渲染就会自动检查。无需另装测试脚本。下面是一条缺少图引用目标时的提示。

```text
[ZUFE-REFERENCE] PDF | index.qmd
  问题  unresolved reference @fig-gone. Check the label and its visibility in this format.
  修复  请搜索此引用，补齐对应的 {#标识} 或改正拼写，并检查该对象在当前格式下是否可见。
```

第一行列出错误码、输出格式和入口文件。分章写作时，在入口与引入的章节中搜索对应字段或标识。修好后重跑同一条命令。

**用 Agent 或脚本导出时**，保留标准错误输出，避免使用 `--quiet`。以命令退出码判定成功，遇到非零值停止后续提交或分发。上次成品和本次编译的中间文件可能仍在磁盘。语法解析、宏包或 LaTeX 自身的错误可能只有原生提示。

## 一、分章与引用

从根目录渲染 `index.qmd`。各章放在 `article/`，在入口按顺序引入：

```markdown
{{< include article/introduction.qmd >}}
{{< include article/method.qmd >}}
```

- `#` / `##` / `###` 对应章 / 节 / 小节。默认只给这三层编号并收入目录。
- `####` 独占一行。`#####` 和 `######` 与后面的普通正文接排，六级标题缩进两字。Word 中标题含链接、脚注或图片，或后面紧跟列表、表格或高公式时，标题可独立成段。
- `.unnumbered` 不编号，`.unlisted` 不进入目录。图片等资源路径按入口文档组织。

遇到四至六级标题时，终端会按输出格式各提醒一次 `[ZUFE-HEADING-DEPTH]`，列出总数和首处标题，渲染继续。请核对标题排版、目录和引用编号。

用 `@sec-...` 引用四至六级标题时，PDF 可能显示最近一个有编号的上级标题的编号，Word 则可能显示完整层级编号。要让两种格式显示相同的文字，可写成 `[小节名称](#sec-example)`，或只按编号引用前三层。

> 示例的 `# 引&nbsp;&nbsp;&nbsp;&nbsp;言` 在两字之间保留四个不换行空格。注意 LaTeX 的 `引~~~~言`，不要直接在 Markdown 标题中写 `~~~~`，普通空格也可能被合并。

硕博长标题可显式断行。定稿时检查封面与中英文扉页的题目和完成日期是否同页。

## 二、入口改名、移动与 Git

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
/papers/thesis.docx
/papers/thesis_files/
```

- 根入口改为 `thesis.qmd` 时去掉上述 `papers/`；移为 `papers/index.qmd` 时将 `thesis` 换成 `index`。
- `_output/` 和各层级复制的 `zufe-quarto` 排版资源会被忽略，`_extensions/` 内的实际源码仍可提交。
- 不建议使用全局 `*.tex`、`*.pdf`，以免隐藏手写 LaTeX 或参考素材。
- `quarto add` 不会配置项目根 `.gitignore`，需按自己的入口和输出位置维护规则。

## 三、图表与文献引用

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

同一篇论文中，每个标题、图、表、公式的标识都应唯一。复制示例后记得同时更新 `{#fig-workflow}` 和引用它的 `@fig-workflow`。重复定义或引用不存在的目标会中止导出。

正文中的独立公式前后各留一个空行即可。PDF 会自动平衡公式与上下两段文字的间距，保留下段首行缩进。无需手动插入空白段落或 `\vspace`。

图注排在图下，表题排在表上。PDF 插图默认使用 `fig-pos: htbp`，即先尝试正文插入位置，版面不允许时可调整到页顶、页底或独立图页。

单张图显式填写的 `fig-pos` 优先，例如 `{#fig-workflow fig-pos="b"}` 指定页底，`fig-pos="H"` 要求就地排版（当前页空间不足时仍可能换页）。

`bibliography` 指向 `.bib`。PDF 使用 BibLaTeX/Biber，Word 使用 CSL，均按 GB/T 7714—2015 排列文献。参考文献自动置于正文与结论之后，不要重复调用 `\printbibliography`；`nocite: '@*'` 可列出全部条目。

## 四、结论

结论作为特殊内容块写在 `article/conclusion.qmd`，并由 `index.qmd` include。扩展会将其固定放在普通正文之后、参考文献之前，不受 include 位置影响，未提供时不输出。

```markdown
::: {.thesis-conclusion}
这里总结研究结果、创新点与展望。
:::
```

只允许一个结论块。标题默认“结论”（字间四个不换行空格），单独起页、不加章号、进入目录，可用 `title` 自定义。不要再添加 `# 结论`，以免重复标题。需要小节时用 `##`，编号为 1、2……（结论中尽量不使用更低层级标题）。

## 五、摘要、附录与致谢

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

附录可有多个，按出现顺序放在参考文献后，自动编号为 A、B……；`title` 只写名称。附录内的图、表、公式分别从 A1、B1……重新编号，仍用 `@fig-…`、`@tbl-…`、`@eq-…` 引用。

摘要和致谢各只允许一个同类块。致谢需写成 `.acknowledgements`，仅写普通的“致谢”标题无法自动匿名。无需手写 `\appendix` 或页码命令。

默认致谢标题采用 `致~~~~谢` 的间距；显式填写 `title` 时按原文输出，例如 `title="致谢"` 不加字间空格。

## 六、代码与原生 LaTeX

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
