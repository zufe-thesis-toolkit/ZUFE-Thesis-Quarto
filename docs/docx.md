# Word 导出

在开发容器或本机 Quarto 的项目根目录运行以下命令。使用系统终端调用 Docker 时，请用 [Compose 命令](docker.md#22-日常导出)。

```sh
quarto render index.qmd --to zufe-thesis-docx
```

打开 `_output/index.docx`，等 Word 分页完成，右键单击目录，选择「更新域 → 更新整个目录」。

> [!CAUTION]
> 具名稿默认附可编辑评阅表。[匿名稿](options.md#四匿名输出)默认另存具名评阅表 `index-review.docx`。**盲审只提交论文主文件。**

## 一、编辑与编号

表格、公式、脚注、代码和示例算法可编辑，插图以图片保留。Word 中的修订不会写回 QMD。

- 新增题注时复制同类题注，保留编号域。
- 调整题注后全选正文，按 F9 更新编号和引用。引用在题注前时，再更新一次。

## 二、环境要求

- **导出**　Quarto 1.10.18+。含 PDF 插图时另需 Poppler 的 `pdftoppm`。项目镜像已包含两者。
- **打开与编辑**　在桌面电脑安装 Word、[模板字体](dependency.md#二字体与许可)和 Cambria Math。缺少字体会影响分页。

## 三、跨页表格

Word 自动分页时重复列标题。需要“续表”时，拆表并让第二段引用第一段的编号。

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

`tbl-colwidths` 统一列宽，正文用 `@tbl-results` 引用整张表。
