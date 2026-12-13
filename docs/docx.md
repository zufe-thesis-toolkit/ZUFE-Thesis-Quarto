# Word 导出

使用本机 Quarto 或开发容器时，在项目根目录运行以下命令。从系统终端调用 Docker 时，请用 [Compose 命令](docker.md#22-日常导出)。

```sh
quarto render index.qmd --to zufe-thesis-docx
```

模板生成 `_output/index.docx`。具名稿默认在文末附可编辑评阅表。在 `zufe-thesis:` 下设置 `review-form: separate` 可单独生成 `_output/index-review.docx`，设置 `none` 可省略。匿名稿的处理见[匿名输出](options.md#四匿名输出)。

## 一、支持内容

### 1.1 编辑与排版

沿用 QMD 正文和 YAML 参数，按稿件类型生成封面、声明、双语摘要、目录、正文、结论、参考文献、附录与致谢。

表格、公式、脚注及示例中的算法和代码可编辑，插图以图片保留。Word 支持修订和批注，修改不会自动写回 QMD。断行和分页可能与 PDF 不同。无法转换的自定义 LaTeX 宏会报错。

### 1.2 目录与编号

> [!IMPORTANT]
> 首次打开或增改章节后，等 Word 完成分页，右键单击目录，选择「更新域 → 更新整个目录」。

目录根据 Word 标题生成。中英文摘要显示为“摘要”和“Abstract”，页码通过书签引用。

- **新增题注**时，复制同类题注并修改说明，保留章号和序号域。
- **增删或移动图、表、公式的题注**后，全选正文并按 F9 更新编号和交叉引用。若引用出现在题注之前，再更新一次。
- **增删脚注**时，Word 自动重排脚注编号。

## 二、环境要求

| 用途 | 要求 |
| --- | --- |
| 导出 | Quarto 1.10.18+。含 PDF 插图时还需 Poppler 的 `pdftoppm`。项目镜像已包含两者 |
| 执行代码单元 | 对应的 Python 或 R 执行器、依赖包和数据 |
| 打开与编辑 | Microsoft Word、[模板字体](dependency.md#二字体与许可)和 Cambria Math。代码使用 Latin Modern Mono 9 / 12 Regular |

> [!NOTE]
> 静态稿件导出无需安装 TeX、Python 或 Word。容器中的字体不会自动安装到桌面电脑，缺少字体会影响 Word 排版。

## 三、跨页表格

Word 自动分页时会在续页重复列标题。若需显示“续表 2.2 跨页数据表”，可在 QMD 中按数据分组拆表，让第二段引用第一段的编号。

```markdown
:::: {tbl-colwidths="[25, 75]"}

| 行号 | 测量值 |
|---:|---:|
| 1 | 3 |

: 跨页数据表 {#tbl-results}

{{< pagebreak >}}

::: {custom-style="Table Caption"}
续[@tbl-results]　跨页数据表
:::

| 行号 | 测量值 |
|---:|---:|
| 25 | 75 |

::::
```

`tbl-colwidths` 统一各段列宽比例。正文用 `@tbl-results` 引用整张表，续表编号随第一段更新。各段均可编辑，后续分组沿用第二段写法。
