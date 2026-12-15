# 写作示例

在 [`index.qmd`](../index.qmd) 填写[封面参数](options.md)，在 [`article/`](../article/) 分章写作。[Word 导出](docx.md)共用同一份正文。

## 一、分章与预览

在 `index.qmd` 顶部的 YAML 后按顺序引入各章。章节文件直接写正文。

```markdown
{{< include article/introduction.qmd >}}

{{< include article/method.qmd >}}
```

- `#`、`##`、`###` 表示章、节、小节。两字章名直接写 `# 引言`，正文和目录自动留出间距。
- `####` 独占一行，五、六级标题与正文接排。用 `.unnumbered` 取消编号，`.unlisted` 从目录排除。
- 移动文件后，更新 `include`、图片和文献路径。路径以入口文件为准。

### 预览

在 [VS Code 开发容器](docker.md#一vs-code-预览)中打开任一章节或 `index.qmd`，点击右上角的 **Preview**，右侧自动打开 PDF。保存后预览自动刷新。

本机也可在完整模板根目录运行 `quarto run preview/live.ts`，打开终端中的链接。

预览跳过计算单元和独立评阅表，不覆盖成品。定稿时运行 `quarto render index.qmd`，检查 `_output/index.pdf`。

## 二、图表、公式与文献

```markdown
![研究框架](assets/workflow.pdf){#fig-model width=80%}

研究框架见 @fig-model。

| 变量 | 含义 |
| --- | --- |
| Innovation | 创新产出 |

: 变量定义 {#tbl-variables}

$$
y = \alpha + \beta x + \varepsilon
$$ {#eq-model}

变量和模型见 @tbl-variables、@eq-model。相关研究见 [@knuth1984]。
```

- [图表和公式](https://quarto.glacia.fun/docs.html#sec-writing)的标识必须唯一。改名时同步修改引用。独立公式前后各留一个空行。
- PDF 图注在下，表题在上。单图用 `fig-pos="b"` 放在页底、`"t"` 放在页顶、`"H"` 放在原处。
- 将文献放入 [`references.bib`](../references.bib)，用 `[@knuth1984]` [引用](https://quarto.glacia.fun/guide.html#guide-bib)。文献表按 GB/T 7714—2015 生成。要列出全部条目，设置 `nocite: '@*'`。

## 三、摘要、结论、附录与致谢

保留示例中的 `:::` 标记，替换中间的文字。各块按[固定页序](options.md#三特殊内容块与页序)排版，无需重复写标题。

```markdown
::: {.abstract-cn}
这里写中文摘要。
:::

::: {.abstract-en}
Write the English abstract here.
:::

::: {.thesis-conclusion}
这里总结研究结果。
:::

::: {.thesis-appendix title="补充推导"}
这里写附录内容。
:::

::: {.acknowledgements}
这里写致谢。
:::
```

附录的 `title` 只写名称，图、表、公式从 A1、B1 等重新编号。

> [!CAUTION]
> 用 `.acknowledgements` 标记致谢，[匿名稿](options.md#四匿名输出)才能自动省略这部分内容。普通标题 `# 致谢` 会保留在正文中。

## 四、代码与算法

用 `python`、`java`、`cpp` 或 `c++` 标记代码围栏，PDF 显示语法配色、边框和行号。

````markdown
```python
values = [2, 3, 4]
print(sum(values) / len(values))
```
````

`{python}` 和 `{r}` 是计算单元，执行时需另备运行环境。跨页算法、外部代码文件和局部字体见[示例附录](../article/appendix.qmd)。PDF 专用排版用 `{=typst}`，Word 另用 `.content-visible when-format="docx"` 提供对应内容。

## 五、渲染失败时

先看首条报错，在入口和各章中搜索提示的字段或标识。

| 提示 | 处理方法 |
| --- | --- |
| `ZUFE-META`、`ZUFE-OPTION` | 检查[字段名和缩进](options.md)，纯数字学号加引号 |
| `ZUFE-REFERENCE`、`ZUFE-DUPLICATE` | 检查引用目标是否存在、标识是否重复 |
| `ZUFE-MATH-WIDTH` | 用 `aligned` 分行，`&` 标记对齐点 |
| `ZUFE-HEADING-DEPTH` | 四至六级标题的编号可能不同，建议只对前三层使用 `@sec-…`。渲染会继续 |

修正后重新导出。渲染失败时，`_output/` 中可能仍是上次的文件。
