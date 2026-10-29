# 参数参考

格式名称为 `zufe-thesis-pdf`。配置写在 `_quarto.yml` 或 `index.qmd` 的 YAML 中；文档设置覆盖项目默认值。只有 `title` 必填，其余文本默认留空。

## Quarto 字段

| 字段 | 用途与要求 | 上游接口 |
| --- | --- | --- |
| `title` | 中文封面题目，必填 | `\thesisTitle` |
| `author` | 单一作者，支持字符串或 Quarto 结构化 `name` | `\yourName` |
| `date` | Quarto 可解析的日期，如 `"2026-06-01"` | `\Today` |
| `date-format` | 如 `"YYYY年M月"`；自由文本改用下表 `date-cn` | 日期显示格式 |
| `bibliography` | `.bib` 路径或路径列表，相对于论文入口 | `\addbibresource` |
| `format` | `zufe-thesis-pdf` | XeLaTeX PDF |
| `classoption` | 其他 ctexbook 选项，如 `twoside`、`fontset=fandol` | class 选项透传 |
| `include-in-header` | 高级 LaTeX 导言区 `.tex` 文件 | 补充宏与配置 |

## `zufe-thesis` 字段

学位、匿名和来源开关通过下表配置，不要重复写入 `classoption`。未知字段和无效枚举、布尔值会报错；例如把 `anonymous` 拼错不会静默生成具名稿。

| 字段 | 类型 / 默认 | 含义 | 上游接口 |
| --- | --- | --- | --- |
| `degree` | `bachelor`（默认）/ `master` / `doctor` | 学位；博士为上游占位页面 | 同名 class 选项 |
| `report-style` | `0`（默认）/ `1` / `2` | 本科论文 / 实践 1 / 实践 2；硕博忽略 | `\reportStyle` |
| `anonymous` | 布尔，`false` | 匿名输出，规则见下 | `anony` |
| `provenance` | 布尔，`true` | 模板来源 PDF 元数据；匿名时关闭 | `false` 对应 `noprovenance` |
| `title-en` | 文本 | 英文题目 | `\thesisTitleEN` |
| `abstract-title` | 文本，默认 `title` | 摘要页中文题目 | `\thesisTitleAbs` |
| `subtitle-enabled` | 布尔，`false` | 是否显示副标题 | `\haveSub{}` |
| `subtitle` / `subtitle-en` | 文本 | 中 / 英文副标题 | `\thesisSubTitle` / `\thesisSubTitleEN` |
| `department` / `major` | 文本 | 学院 / 专业 | `\deptName` / `\majorName` |
| `student-id` | 文本 | 学号，带引号保留前导零 | `\yourStudentID` |
| `supervisor` / `class` | 文本 | 导师 / 班级 | `\mentorName` / `\className` |
| `date-cn` | 文本，默认格式化的 `date` | 中文日期原样覆盖，允许 `"20xx年6月"` | `\Today` |
| `date-en` | 文本 | 英文日期，独立填写，如 `"June 2026"` | `\TodayEN` |
| `keywords-cn` / `keywords-en` | 文本或文本列表 | 中 / 英文关键词 | `\keywordsCN` / `\keywordsEN` |

使用自由日期文本时可省略 `date`，直接填写 `zufe-thesis.date-cn`。关闭副标题只需设 `subtitle-enabled: false`，无需删除内容。完整配置可直接修改 [starter](../index.qmd)，不必另复制一套示例。

封面题目需断行时可用 Markdown 硬换行，摘要题目单独设置：

```yaml
title: |
  数字金融与企业创新\
  基于上市公司数据的研究
zufe-thesis:
  abstract-title: "数字金融与企业创新：基于上市公司数据的研究"
```

## 内容块与页序

| QMD 内容块 | 用途 | 上游接口 |
| --- | --- | --- |
| `.abstract-cn` / `.abstract-en` | 中 / 英文摘要，各一个 | `\abstractCN` / `\abstractEN` |
| `.thesis-appendix` | 可多个，`title` 默认“附录” | `\unnumchapter` |
| `.acknowledgements` | 一个，`title` 默认“致谢” | `\unnumchapter` + 致谢包含规则 |

写法见 [写作示例](writing.md)。页序为封面 → 声明 → 硕博扉页 → 双语摘要 → 目录 → 正文 → 参考文献 → 附录 → 致谢 → 硕博封底。本科实践省略声明和致谢；未提供的附录、致谢不输出。

## 匿名输出

设置 `anonymous: true` 后：

- 直接传入上游 `anony` 选项，由 class 替换学校名称与标识；学校代码显示 `XXXXX`，封面个人字段显示“匿名”（包括硕博学院／专业）。
- 由上游省略致谢、封底并关闭模板来源元数据；声明／授权页和中英文扉页仍按学位类型输出，本科实践报告不输出声明页。
- 不再额外清空作者、学号、导师、学院、专业、班级等底层字段，也不清理 PDF Author、Subject、Keywords、Creator、Producer 等属性；例如正常的 PDF 作者设置仍可能保留原作者。
- 正文、图片、参考文献及 raw LaTeX 不自动改写；源文件和 Git 历史也不会被清理。提交盲审前自行检查最终文件是否符合接收方要求。

本次为破坏性简化，匿名行为以 [上游 v1.2.2](https://github.com/sqsssq/ZUFE-Thesis/tree/8a98f05c22fe463c3399badb5cb94dd2ab31317e) 为准，不保留旧版额外保护。匿名封面占位符和页面数量需重新验收，不能沿用旧版像素一致结论。单独设置 `provenance: false` 只关闭来源标记，不会匿名化论文。
