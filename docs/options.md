# 参数参考

PDF 格式为 `zufe-thesis-pdf`，Word 格式为 `zufe-thesis-docx`。在 `index.qmd` 顶部的 YAML 填写论文元数据。写在 `_quarto.yml` 中的设置适用于整个项目，文档内的同名设置优先。只有 `title` 必填。

## 一、Quarto 字段

| 字段 | 用途与要求 |
| --- | --- |
| `title` | 中文封面题目，必填 |
| `author` | 单一作者，支持字符串或含 `name` 的 Quarto 作者对象 |
| `authors` | Quarto 的作者列表写法，论文只接受一位作者 |
| `date` | 完成日期，如 `"2026-06-01"`，自动生成中文年月和硕博英文扉页的年月 |
| `date-format` | 可选的 Quarto 日期显示格式，通常省略 |
| `output-file` | 自定义输出文件名。独立评阅表沿用此名称并加 `-review`，如 `论文.pdf` 对应 `论文-review.pdf` |
| `bibliography` | `.bib` 路径或路径列表，相对于论文入口 |
| `nocite` | 额外列入文献表的引用键，如 `'@*'` 表示列出全部条目 |
| `lang` | 正文语言，示例项目设为 `zh` |
| `format` | `zufe-thesis-pdf` 使用 XeLaTeX，`zufe-thesis-docx` 导出可编辑 Word。见 [DOCX 说明](docx.md) |
| `toc` | PDF 是否生成目录，默认 `true`。Word 目录使用下方的 `docx-toc` |
| `toc-depth` | 目录收录的标题层数，模板默认 3，Word 支持 1 到 9 |
| `classoption` | 其他 ctexbook 选项，如 `twoside`；不能用 `fontset` 覆盖内置字体映射 |
| `include-in-header` | 高级 LaTeX 导言区 `.tex` 文件 |

以上为本模板常用的顶层字段。Quarto 的完整格式选项见 [PDF 参考](https://quarto.org/docs/reference/formats/pdf.html) 和 [Word 参考](https://quarto.org/docs/reference/formats/docx.html)。

## 二、`zufe-thesis` 字段

以下列出扩展接受的全部字段，均写在 `zufe-thesis:` 下。未知字段或无效的枚举、布尔值会在渲染时报告错误。

| 字段 | 类型 / 默认 | 用途 |
| --- | --- | --- |
| `degree` | `bachelor`（默认）、`master`、`doctor` | 选择学位。硕博论文按学校《博士、硕士学位论文撰写规定》排版，并选用对应学位的校内评阅书 |
| `report-style` | `0`（默认）、`1`、`2` | 本科毕业论文、专业实践 1、专业实践 2。硕博由 `degree` 决定 |
| `anonymous` | 布尔，默认 `false` | 生成匿名稿，身份字段及评阅表的处理见第四节 |
| `review-form` | `append`（默认）、`separate`、`none` | 依次为附在论文末尾、在论文旁生成 `<论文名>-review.pdf` 或 `<论文名>-review.docx`、省略评阅表。文件格式跟随本次渲染 |
| `title-en` | 文本，默认空 | 英文题目，用于本科英文摘要或硕博英文扉页 |
| `subtitle` | 文本，默认空 | 中文副标题。省略或留空时，中英文页面均隐藏副标题 |
| `subtitle-en` | 文本，默认空 | 中文副标题的英文译文。留空时英文页面只显示主标题 |
| `department` | 文本，默认空 | 所在学院 |
| `major` | 文本，默认空 | 专业名称 |
| `student-id` | 文本，默认空 | 学号。用引号保留前导零 |
| `supervisor` | 文本，默认空 | 指导教师姓名 |
| `class` | 文本，默认空 | 本科班级 |
| `keywords-cn` | 文本或列表，默认空 | 中文摘要关键词，列表用中文分号分隔 |
| `keywords-en` | 文本或列表，默认空 | 英文摘要关键词按学校规定用小写排印，列表用英文分号分隔 |

### 高级字段

普通稿件可以省略以下各项，只在确有对应要求时设置。

| 字段 | 类型 / 默认 | 用途 |
| --- | --- | --- |
| `abstract-title` | 文本，默认取 `title` | 单独指定本科论文或实践报告中文摘要页的题目。硕博摘要使用固定标题 |
| `defense-committee` | 姓名列表，默认留空 | 填写博士论文中文扉页的答辩组成员，如 `["张三", "李四"]`。匿名稿自动隐藏名单 |
| `date-cn` | 文本，默认由 `date` 生成 | 覆盖中文封面和硕博中文扉页的日期，按原文显示，如 `"20xx年6月"` |
| `date-en` | 文本，默认由 `date` 生成 | 覆盖硕博英文扉页的日期，按原文显示，如 `"June 2026"` |
| `docx-toc` | 布尔，默认 `true` | 在 Word 摘要后生成可编辑目录，设为 `false` 可省略 |
| `provenance` | 布尔，默认 `true` | 在具名 PDF 的文档属性中写入模板名称、版本和来源。设为 `false` 可关闭，匿名 PDF 自动关闭 |

例如，`date: "2026-06-01"` 在中文页显示为“2026年6月”，硕博英文扉页显示为“June 2026”。若直接给出自由格式的 `date-cn` 和 `date-en`，可省略 `date`。

使用独立评阅表且需要给 PDF 改名时，在 YAML 设置 `output-file` 可以同时命名两个文件。Quarto 的 PDF 命令行 `-o` 在渲染结束后单独重命名主文件。重新渲染会更新自动生成的独立评阅表。若同名文件已被批注、签字或替换，模板会保留该文件并在生成新表时提示先改名。

字体由模板加载，本机所需字体见[依赖说明](dependency.md#二字体与许可)。

封面题目需断行时可用 Markdown 硬换行，摘要题目单独设置：

```yaml
title: |
  数字金融与企业创新\
  基于上市公司数据的研究
zufe-thesis:
  abstract-title: "数字金融与企业创新：基于上市公司数据的研究"
```

## 三、特殊内容块与页序

| 特殊 QMD 内容块 | 用途 |
| --- | --- |
| `.abstract-cn` | 中文摘要，最多一个 |
| `.abstract-en` | 英文摘要，最多一个 |
| `.thesis-conclusion` | 一个，固定在普通正文后、文献前；`title` 默认“结论”（字间四个不换行空格） |
| `.thesis-appendix` | 可多个，按照 include 顺序自动编号为附录 A、B……；`title` 只写名称，可省略 |
| `.acknowledgements` | 一个，`title` 默认“致谢”；自定义标题按原文输出 |

写法见 [写作示例](writing.md)。页序为封面 → 声明 → 硕博扉页 → 双语摘要 → 目录 → 普通正文 → 结论 → 参考文献 → 附录 → 致谢 → 硕博封底。本科实践省略声明和致谢，未提供的结论、附录、致谢不输出。

具名 PDF 和 Word 默认在文末附评阅表，Word 中的表格可直接编辑。本科按论文或实践类型选取一页评阅单，硕博分别使用三页校内评阅书。模板从封面资料预填相应栏目，成绩、评语、签名及送审编号留给评阅流程填写。

## 四、匿名输出

设置 `anonymous: true` 后：

- 省略 `review-form` 或填写 `append` 时，终端提示改按 `separate` 生成评阅表。评阅表保留校名及适用的预填资料，送盲审时只提交论文主文件。
- 学校名称替换为占位符，学校代码显示 `XXXXX`，封面个人字段显示“匿名”（包括硕博学院／专业）。
- 匿名稿省略致谢。本科论文保留声明页，专业实践报告省略声明页。硕博匿名稿省略声明、授权和答辩组名单，保留中英文扉页及无身份信息的封底。
- YAML 中的作者及其他身份字段仍保留；匿名输出不自动写入 PDF 的 Author 属性，具名输出正常写入作者。自行插入的 LaTeX 或其他 PDF 元数据不自动清理。
- 正文、图片、参考文献及 raw LaTeX 不自动改写；源文件和 Git 历史也不会被清理。提交盲审前自行检查最终文件是否符合接收方要求。
