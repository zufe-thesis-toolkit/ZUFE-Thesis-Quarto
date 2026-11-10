# 参数参考

格式名称为 `zufe-thesis-pdf`，开发中的 Word 格式为 `zufe-thesis-docx`。配置写在 `_quarto.yml` 或 `index.qmd` 的 YAML 中；文档设置覆盖项目默认值。只有 `title` 必填，其余文本默认留空。

## 一、Quarto 字段

| 字段 | 用途与要求 |
| --- | --- |
| `title` | 中文封面题目，必填 |
| `author` | 单一作者，支持字符串或 Quarto 结构化 `name` |
| `date` | Quarto 可解析的日期，如 `"2026-06-01"` |
| `date-format` | 如 `"YYYY年M月"`；自由文本改用下表 `date-cn` |
| `bibliography` | `.bib` 路径或路径列表，相对于论文入口 |
| `format` | `zufe-thesis-pdf` 使用 XeLaTeX；`zufe-thesis-docx` 导出可编辑 Word，见 [DOCX 说明](docx.md) |
| `classoption` | 其他 ctexbook 选项，如 `twoside`；不能用 `fontset` 覆盖内置字体映射 |
| `include-in-header` | 高级 LaTeX 导言区 `.tex` 文件 |

## 二、`zufe-thesis` 字段

学位、匿名和来源开关通过下表配置，不要重复写入 `classoption`。未知字段和无效枚举、布尔值会报错；例如把 `anonymous` 拼错不会静默生成具名稿。

| 字段 | 类型 / 默认 | 含义 |
| --- | --- | --- |
| `degree` | `bachelor`（默认）/ `master` / `doctor` | 学位；博士沿用硕士版式，未验证博士规范 |
| `report-style` | `0`（默认）/ `1` / `2` | 本科论文 / 实践 1 / 实践 2；硕博忽略 |
| `anonymous` | 布尔，`false` | 匿名输出，规则见下 |
| `provenance` | 布尔，`true` | 模板来源 PDF 元数据；匿名时关闭 |
| `docx-toc` | 布尔，`true` | 仅 Word：在摘要后插入目录；不要改成通用的 `toc: true` |
| `title-en` | 文本 | 英文题目 |
| `abstract-title` | 文本，默认 `title` | 摘要页中文题目 |
| `subtitle-enabled` | 布尔，`false` | 是否显示副标题 |
| `subtitle` / `subtitle-en` | 文本 | 中 / 英文副标题 |
| `department` / `major` | 文本 | 学院 / 专业 |
| `student-id` | 文本 | 学号，带引号保留前导零 |
| `supervisor` / `class` | 文本 | 导师 / 班级 |
| `date-cn` | 文本，默认格式化的 `date` | 中文日期原样覆盖，允许 `"20xx年6月"` |
| `date-en` | 文本 | 英文日期，独立填写，如 `"June 2026"` |
| `keywords-cn` / `keywords-en` | 文本或文本列表 | 中 / 英文关键词 |

字体由模板直接加载；本机放置字体的方式见[依赖说明](dependency.md#二字体与许可)。

使用自由日期文本时可省略 `date`，直接填写 `zufe-thesis.date-cn`。关闭副标题只需设 `subtitle-enabled: false`，无需删除内容。完整配置可直接修改 [入口示例](../index.qmd)。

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
| `.abstract-cn` / `.abstract-en` | 中 / 英文摘要，各一个 |
| `.thesis-conclusion` | 一个，固定在普通正文后、文献前；`title` 默认“结论”（字间四个不换行空格） |
| `.thesis-appendix` | 可多个，按照 include 顺序自动编号为附录 A、B……；`title` 只写名称，可省略 |
| `.acknowledgements` | 一个，`title` 默认“致谢”；自定义标题按原文输出 |

写法见 [写作示例](writing.md)。页序为封面 → 声明 → 硕博扉页 → 双语摘要 → 目录 → 普通正文 → 结论 → 参考文献 → 附录 → 致谢 → 硕博封底。本科实践省略声明和致谢，未提供的结论、附录、致谢不输出。

## 四、匿名输出

设置 `anonymous: true` 后：

- 学校名称替换为占位符，学校代码显示 `XXXXX`，封面个人字段显示“匿名”（包括硕博学院／专业）。
- 省略致谢、封底并关闭模板来源元数据；声明／授权页和中英文扉页仍按学位类型输出，本科实践报告不输出声明页。
- YAML 中的作者及其他身份字段仍保留；匿名输出不自动写入 PDF 的 Author 属性，具名输出正常写入作者。自行插入的 LaTeX 或其他 PDF 元数据不自动清理。
- 正文、图片、参考文献及 raw LaTeX 不自动改写；源文件和 Git 历史也不会被清理。提交盲审前自行检查最终文件是否符合接收方要求。

单独设置 `provenance: false` 只关闭来源标记，不会匿名化论文。
