# 参数参考

在 [`index.qmd`](../index.qmd) 顶部填写 YAML。**只有 `title` 必填。** 文档内的设置优先于 `_quarto.yml`。[查看封面示例](https://quarto.glacia.fun/docs.html#sec-yaml)

## 一、Quarto 字段

| 字段 | 用途与要求 |
| --- | --- |
| `title` | 中文封面题目 |
| `author` | 作者姓名，可用字符串或含 `name` 的作者对象 |
| `authors` | 作者列表写法，论文只接受一位作者 |
| `date` | 完成日期，如 `"2026-06-01"`，自动生成中文年月和硕博英文扉页年月 |
| `date-format` | Quarto 日期显示格式，通常省略 |
| `output-file` | 输出文件名。独立评阅表沿用主文件名并加 `-review`，如 `论文-review.pdf` |
| `bibliography` | 相对于论文入口的 `.bib` 路径或路径列表 |
| `nocite` | 额外列入文献表的引用键，`'@*'` 表示全部条目 |
| `lang` | 正文语言，示例项目为 `zh` |
| `format` | `zufe-thesis-pdf` 使用 Quarto 内置的 Typst，`zufe-thesis-docx` 导出[可编辑 Word](docx.md) |
| `toc` | PDF 是否生成目录，默认 `true`。Word 使用 `docx-toc` |
| `toc-depth` | 目录收录的标题层数，默认 3，Word 支持 1 至 9 |
| `number-depth` | Word 标题编号深度，默认 3，与目录深度独立 |
| `include-in-header` | 在 PDF 中引入 `.typ` 文件，见[原生排版](writing.md#四代码与算法) |

其他选项见 Quarto 的 [Typst 参考](https://quarto.org/docs/reference/formats/typst.html)和 [Word 参考](https://quarto.org/docs/reference/formats/docx.html)。

## 二、`zufe-thesis` 字段

以下字段缩进两格，写在 `zufe-thesis:` 下。

```yaml
zufe-thesis:
  degree: master
  student-id: "00123"
```

### 2.1 常用字段

| 字段 | 类型或取值 | 用途 |
| --- | --- | --- |
| `degree` | `bachelor`（默认）、`master`、`doctor` | 选择学位与评阅表。博士占位模板沿用硕士主体版式 |
| `report-style` | `0`（默认）、`1`、`2` | 分别为本科毕业论文、专业实践一、专业实践二。硕博无需设置 |
| `anonymous` | 布尔，默认 `false` | [生成匿名稿](#四匿名输出) |
| `review-form` | `append`（默认）、`separate`、`none` | 附在文末、单独导出或省略。独立文件与主文件格式相同 |
| `title-en` | 文本，默认空 | 英文摘要和硕博英文扉页的题目 |
| `subtitle` | 文本，默认空 | 中文副标题。留空时中英文页面均隐藏副标题 |
| `subtitle-en` | 文本，默认空 | 英文副标题。留空时英文页面只显示主标题 |
| `department` | 文本，默认空 | 所在学院 |
| `major` | 文本，默认空 | 专业名称 |
| `student-id` | 文本，默认空 | 纯数字学号须加引号，如 `"00123"` |
| `supervisor` | 文本，默认空 | 指导教师姓名 |
| `class` | 文本，默认空 | 本科班级 |
| `keywords-cn` | 文本或列表，默认空 | 中文关键词，列表以中文分号分隔 |
| `keywords-en` | 文本或列表，默认空 | 英文关键词，保留原大小写，列表以英文分号分隔 |

### 2.2 高级字段

| 字段 | 类型与默认值 | 用途 |
| --- | --- | --- |
| `abstract-title` | 文本，默认取 `title` | 单独指定中文摘要页题目 |
| `date-cn` | 文本，默认由 `date` 生成 | 覆盖中文封面与硕博中文扉页日期，按原文显示 |
| `date-en` | 文本，默认由 `date` 生成 | 覆盖硕博英文扉页日期，按原文显示 |
| `docx-toc` | 布尔，默认 `true` | 在 Word 摘要后生成可编辑目录 |
| `provenance` | 布尔，默认 `true` | 在具名 PDF 属性中写入模板名称、版本和来源。匿名 PDF 自动关闭 |

### 2.3 日期与长标题

`date: "2026-06-01"` 在中文页显示为“2026年6月”，在硕博英文扉页显示为“June 2026”。若分别填写 `date-cn` 和 `date-en`，可省略 `date`。

硕博封面主标题自动换行时保留末尾两字。手动断行可在行尾加反斜杠，并用 `abstract-title` 给摘要页指定单行题目。

```yaml
title: |
  数字金融与企业创新\
  基于上市公司数据的研究
zufe-thesis:
  abstract-title: "数字金融与企业创新：基于上市公司数据的研究"
```

## 三、特殊内容块与页序

封面 → 声明 → 硕博扉页 → 摘要 → 目录 → 正文 → 结论 → 参考文献 → 附录 → 致谢 → 硕博封底。本科实践省略声明和致谢。

| [内容块写法](writing.md#三摘要结论附录与致谢) | 用途 |
| --- | --- |
| `.abstract-cn` | 中文摘要，最多一个 |
| `.abstract-en` | 英文摘要，最多一个 |
| `.thesis-conclusion` | 结论，最多一个 |
| `.thesis-appendix` | 附录，按引入顺序编号 A 至 Z |
| `.acknowledgements` | 致谢，最多一个，匿名稿自动省略 |

具名稿默认在文末附本科评阅单（一页）或硕博评阅书（三页）。模板预填封面资料，成绩、评语和签名留空。

用 `review-form: separate` 单独生成评阅表。用 `output-file` 同时命名主文件和评阅表，如 `论文.pdf` 与 `论文-review.pdf`。若表格已批注或签字，请先另存。

## 四、匿名输出

在 `zufe-thesis:` 下设置 `anonymous: true` 并重新导出。模板隐藏校名、封面身份信息和 PDF 作者，省略致谢与封底。评阅表默认单独生成，无需时设置 `review-form: none`。

> [!CAUTION]
> **盲审只提交论文主文件。** 独立评阅表保留校名和个人资料。请检查正文、图片、文献与文档属性，避免泄露身份。
