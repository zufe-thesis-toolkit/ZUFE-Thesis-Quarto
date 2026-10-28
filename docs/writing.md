# 写作指南

## 按章节组织文件

论文入口是 `index.qmd`，每章可单独放在 `article/`。在入口中按顺序引入：

```markdown
{{< include article/abstract.qmd >}}

{{< include article/introduction.qmd >}}

{{< include article/method.qmd >}}

{{< include article/results.qmd >}}

{{< include article/appendix.qmd >}}

{{< include article/acknowledgements.qmd >}}
```

`article/` 下的文件写正文即可，不要重复放文档 YAML。统一从项目根目录渲染 `index.qmd`；include 中的图片、代码和其他资源路径也应按入口文档组织，例如使用 `images/model.png`。

```markdown
# 绪论 {#sec-introduction}

这里是正文。方法见 @sec-methods。

## 研究背景

这里是节内容。

### 研究问题

这里是小节内容。
```

`#`、`##`、`###` 分别对应章、节、小节。`# 标题 {.unnumbered}` 可声明不编号章节；是否进入目录仍遵循 Quarto 的 `.unlisted` 设置。图、表、公式需要章节编号时，应放在正常编号的正文章节中。

## 双语摘要

摘要分别放进专用内容块，不需要自己写“摘要”标题：

```markdown
::: {.abstract-cn}
本文研究数字金融对企业创新的影响，并说明研究目的、方法、结果与结论。
:::

::: {.abstract-en}
This study examines the effect of digital finance on corporate innovation.
:::
```

关键词放在 YAML 的 `keywords-cn` / `keywords-en` 中；摘要题目默认使用 `title`，需要单独的摘要题目时填写 `abstract-title`。两种摘要采用上游模板的双语排版，不要额外插入分页命令。

## 图、表与公式

使用 Quarto 的标签和交叉引用。标签前缀分别为 `fig-`、`tbl-`、`eq-` 和章节的 `sec-`。

```markdown
![研究框架](images/framework.png){#fig-framework width=80%}

@fig-framework 展示研究路径。

| 变量 | 含义 |
| --- | --- |
| Innovation | 企业创新产出 |
| Finance | 数字金融水平 |

: 变量定义 {#tbl-variables}

回归模型见 @eq-model，变量含义见 @tbl-variables。

$$
y_{it} = \alpha + \beta x_{it} + \varepsilon_{it}
$$ {#eq-model}
```

图表遵循原模板的章节编号；数学内容使用 LaTeX 数学语法。不要手写“图 1.1”或“表 2.1”，否则插入内容后编号容易失效。长表、跨页表格和复杂浮动体应在完整 PDF 中检查分页。

## 参考文献

YAML 声明 `.bib` 文件：

```yaml
bibliography: references.bib
```

正文使用 `[@文献键]` 或 `@文献键`，例如：

```markdown
已有研究讨论了这一关系 [@example2026]。
```

扩展使用原模板的 BibLaTeX、Biber 和 GB/T 7714—2015 样式。参考文献统一出现在正文之后、附录之前；无需自己添加 `# 参考文献` 或再次调用 `\printbibliography`。不要同时加载另一套 BibLaTeX/natbib 配置或用 CSL 选项替换本格式的参考文献后端。

正文只会列出被引用的条目。需要列出未引用条目时可使用 Quarto 的 `nocite`，例如 `nocite: '@*'`；定稿时应确认确实需要列出全部条目。

## 附录与致谢

每个附录使用一个内容块，`title` 指定在页面与目录中显示的标题。块内直接写内容；需要下一级标题时使用 `##`。

```markdown
::: {.thesis-appendix title="附录 A 补充推导"}
这里是附录正文。

## 推导步骤

继续写作。
:::

::: {.thesis-appendix title="附录 B 变量清单"}
这里是第二个附录。
:::

::: {.acknowledgements}
感谢在论文写作过程中提供帮助的老师与同学。
:::
```

省略 `title` 时，附录标题为“附录”、致谢标题为“致谢”。扩展把这些部分放到参考文献之后；不需要在正文插入 LaTeX 的 `\appendix` 或 `\unnumchapter`。本科专业实践和匿名模式会按规则省略致谢。

## 代码与计算

展示代码使用普通 fenced code block，例如：

````markdown
```python
def innovation_index(patents, employees):
    return patents / employees
```
````

实际执行 Python/R 代码仍使用 Quarto 的计算单元语法，例如 ```` ```{python} ````。Python/R 及其依赖属于论文项目的计算环境，扩展不会安装它们。第一次调整计算、图片或长表后，应渲染完整论文，检查结果和分页。

## 高级 LaTeX 入口

普通写作无需 LaTeX。遇到复杂算法、手工表格或上游提供的低层命令时，可以在 QMD 中保留 raw LaTeX：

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

原模板的 `\mystsong`、`\mystkaiti`、`\xihei`、`\lishu`、字号命令以及 `breakablealgorithm` 等保留可用。局部字体命令应使用分组，避免影响后续内容：

````markdown
```{=latex}
{\mystsong 生僻字示例：垚瑄}
```
````

raw LaTeX 直接参与 PDF 编译，其内部页序、计数器与隐私信息由作者负责。使用它后应检查相关页面，不能依赖扩展自动纠正自定义命令。

## 定稿检查

1. 替换所有示例文字与封面信息；确认学位和本科报告类型。
2. 完整运行 `quarto render index.qmd --to zufe-thesis-pdf`，解决未定义引用、缺字及缺少资源警告。
3. 查看封面、声明、摘要、目录、正文、参考文献、附录与致谢，检查页码、字体、图表和分页。
4. 匿名稿额外检查正文、图片、PDF 属性和交付文件名中的身份信息。
