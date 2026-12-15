# 参数参考

在 `index.qmd` 顶部的 YAML 中填写论文信息。**只有 `title` 必填。** `_quarto.yml` 提供项目默认值，文档内的同名字段优先。可对照[示例源文件](../index.qmd)和[封面效果](https://quarto.glacia.fun/docs.html#sec-yaml)。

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
| `number-depth` | Word 默认给前三层标题编号。可单独调整[编号深度](writing.md#一分章与引用)，不影响目录深度 |
| `include-in-header` | PDF 可引入 `.typ` 文件，旧稿见[兼容范围](writing.md#62-旧稿与原生排版) |

其他格式选项见 Quarto 的 [Typst 参考](https://quarto.org/docs/reference/formats/typst.html)和 [Word 参考](https://quarto.org/docs/reference/formats/docx.html)。模板字体见[依赖说明](dependency.md#二字体与许可)。

## 二、`zufe-thesis` 字段

以下字段都写在 `zufe-thesis:` 下。使用未知字段、无效取值或把论文专用字段放错层级会中止渲染。请按错误提示核对字段、缩进和分组名。

```yaml
zufe-thesis:
  degree: master
  anonymous: true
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
| `student-id` | 文本，默认空 | 纯数字学号须加引号，如 `"00123"`。直接填数字会中止渲染，以免丢失前导零或末位 |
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

硕博 PDF 封面的中文主标题自动换行时，末尾两个汉字会留在同一行。需要指定断行位置时，在行尾加反斜杠。用 `abstract-title` 给摘要页指定单行题目。

```yaml
title: |
  数字金融与企业创新\
  基于上市公司数据的研究
zufe-thesis:
  abstract-title: "数字金融与企业创新：基于上市公司数据的研究"
```

## 三、特殊内容块与页序

### 3.1 内容块

| QMD 内容块 | 用途与限制 |
| --- | --- |
| `.abstract-cn` | 中文摘要，最多一个 |
| `.abstract-en` | 英文摘要，最多一个 |
| `.thesis-conclusion` | 结论，最多一个。默认标题为“结论”，字间留四个不换行空格 |
| `.thesis-appendix` | 附录，最多 26 个。按引入顺序编号 A 至 Z，`title` 只写名称，可省略 |
| `.acknowledgements` | 致谢，最多一个。默认标题为“致谢”，自定义 `title` 按原文输出 |

每个非空块只承担一种用途。用 `:::` 结束当前块后再写下一个。空块不占名额。写法见[结论](writing.md#四结论)和[摘要、附录与致谢](writing.md#五摘要附录与致谢)。

### 3.2 页序与评阅表

封面 → 声明 → 硕博扉页 → 双语摘要 → 目录 → 普通正文 → 结论 → 参考文献 → 附录 → 致谢 → 硕博封底。

本科实践省略声明和致谢。未提供的结论、附录和致谢不输出。

具名稿默认在文末附评阅表。本科按稿件类型选用一页评阅单，硕博各用三页校内评阅书。模板预填封面资料，成绩、评语、签名和送审编号留空。Word 表格可直接编辑。

> [!TIP]
> 用 YAML 的 `output-file` 同时命名主文件和独立评阅表，如 `论文.pdf` 与 `论文-review.pdf`。PDF 命令行选项 `-o` 只在渲染后重命名主文件。

重新渲染会更新自动生成的独立评阅表。若同名文件已被批注、签字或替换，模板会保留它，并在生成新表前提示改名。

## 四、匿名输出

在 `zufe-thesis:` 下设置 `anonymous: true` 并重新渲染。

- 校名替换为占位符，学校代码显示 `XXXXX`，封面个人字段显示“匿名”，包括硕博学院和专业。
- 省略致谢与封底。声明、授权页和中英文扉页按学位类型输出，本科实践不输出声明页。
- 匿名 PDF 不自动写入 Author 属性。具名 PDF 正常写入作者。
- 省略 `review-form` 或设为 `append` 时，扩展会提示并自动按 `separate` 单独生成评阅表。设为 `none` 时不生成评阅表。

> [!CAUTION]
> **盲审只提交论文主文件。** 独立评阅表保留校名和预填资料。正文、图片、参考文献、原生排版内容及自定义 PDF 元数据需自行检查。源文件中的身份字段和 Git 历史会保留。
