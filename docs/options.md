# 参数参考

扩展格式名称为 `zufe-thesis-pdf`。通用信息使用 Quarto 字段，学校模板专用信息放在 `zufe-thesis:` 中。配置可位于 `_quarto.yml` 或 `index.qmd` 的 YAML；同一个字段只维护一处，文档中的设置可覆盖项目默认值。

## Quarto 标准字段

| 字段 | 用途 | 默认与要求 |
| --- | --- | --- |
| `title` | 中文封面题目 | 必填 |
| `author` | 论文作者 | 可用字符串或 Quarto 的结构化作者 `name`；学位论文使用单一作者 |
| `date` | 封面、中文扉页完成日期 | 使用 Quarto 可解析的日期，如 `"2026-06-01"`；任意文本使用 `zufe-thesis.date-cn` |
| `date-format` | 标准日期的显示格式 | 例如 `"YYYY年M月"` 把上述日期显示为“2026年6月” |
| `bibliography` | BibTeX 数据文件 | 字符串或文件列表；路径相对于论文入口 |
| `format` | 输出格式 | `zufe-thesis-pdf` |
| `classoption` | 传递给上游文档类/ctexbook 的高级选项 | 如 `twoside`；学位、匿名、来源开关请使用下表的专用字段 |
| `include-in-header` | 高级 LaTeX 导言区补充 | 按 Quarto 语法提供 `.tex` 文件；通常不需要 |

空白信息不会自动生成虚构作者或日期。首次写作可以从示例字段开始，但定稿前应逐项替换。

## 模板字段

以下字段均写在 `zufe-thesis:` 下。

| 字段 | 类型 / 可选值 | 默认 | 含义 |
| --- | --- | --- | --- |
| `degree` | `bachelor` / `master` / `doctor` | `bachelor` | 学位入口；博士沿用上游占位页面 |
| `report-style` | `0` / `1` / `2` | `0` | 本科毕业论文 / 专业实践 1 / 专业实践 2；硕博忽略此值 |
| `anonymous` | 布尔值 | `false` | 启用本扩展的匿名输出规则 |
| `provenance` | 布尔值 | `true` | 保留上游模板来源 PDF 元数据；匿名时强制关闭 |
| `title-en` | 文本 | 空 | 英文题目 |
| `abstract-title` | 文本 | 使用 `title` | 摘要页的中文题目，可与封面不同 |
| `subtitle-enabled` | 布尔值 | `false` | 是否显示副标题 |
| `subtitle` | 文本 | 空 | 中文副标题 |
| `subtitle-en` | 文本 | 空 | 英文副标题 |
| `department` | 文本 | 空 | 所在学院 |
| `major` | 文本 | 空 | 专业名称 |
| `student-id` | 文本 | 空 | 学号；带引号可保留前导零 |
| `supervisor` | 文本 | 空 | 指导教师 |
| `class` | 文本 | 空 | 班级，本科封面使用 |
| `date-cn` | 文本 | 使用格式化后的 `date` | 中文完成日期原样覆盖，可填 `"二〇二六年六月"` 或 `"20xx年6月"` |
| `date-en` | 文本 | 空 | 英文扉页日期，如 `"June 2026"`；不会自动翻译 `date` |
| `keywords-cn` | 文本或文本列表 | 空 | 中文关键词 |
| `keywords-en` | 文本或文本列表 | 空 | 英文关键词 |

摘要正文使用 `.abstract-cn` / `.abstract-en` 内容块，见 [写作指南](writing.md#双语摘要)。正文较长时不必塞进 YAML。

## 完整信息示例

```yaml
title: "数字金融与企业创新"
author: "张同学"
date: "2026-06-01"
date-format: "YYYY年M月"
bibliography: references.bib
format: zufe-thesis-pdf
zufe-thesis:
  degree: master
  report-style: 0
  anonymous: false
  provenance: true
  title-en: "Digital Finance and Corporate Innovation"
  abstract-title: "数字金融与企业创新"
  subtitle-enabled: true
  subtitle: "基于上市公司数据的研究"
  subtitle-en: "Evidence from Listed Companies"
  department: "金融学院"
  major: "金融学"
  student-id: "202200000001"
  supervisor: "李老师"
  class: "金融学2201"
  date-en: "June 2026"
  keywords-cn: [数字金融, 企业创新, 融资约束]
  keywords-en: [Digital finance, Corporate innovation, Financing constraints]
```

关闭副标题时设置 `subtitle-enabled: false`，可以保留已写的副标题内容。`report-style` 的有效值只有 `0`、`1`、`2`；不属于这些值的输入应先修正，而不是依赖 LaTeX 在编译中猜测。

Quarto 会先解析 `date`，不能把 `"2026年6月"` 等任意文本直接当作标准日期。如果需要原模板允许的自由日期文本，可以省略 `date` 并设置：

```yaml
zufe-thesis:
  date-cn: "二〇二六年六月"
  date-en: "June 2026"
```

`date-cn` 有值时优先于标准 `date` 的显示结果，英文日期始终独立填写。

封面题目需要手动断行时，可用 Markdown 的硬换行，并为摘要提供不含换行的独立题目：

```yaml
title: |
  数字金融与企业创新\
  基于上市公司数据的研究
zufe-thesis:
  abstract-title: "数字金融与企业创新：基于上市公司数据的研究"
```

只有一个中文摘要块、一个英文摘要块和一个致谢块；附录块可有多个。重复声明同一种摘要或致谢会报错，避免静默覆盖内容。

## 页面编排

非匿名模式沿用上游顺序：封面 → 声明/授权页 → 硕博中英文扉页 → 双语摘要 → 目录 → 正文 → 参考文献 → 附录 → 致谢 → 硕博封底。

- 本科实践 1/2 不输出声明与致谢。
- 本科没有硕博中英文扉页或封底。
- 参考文献由 `.bib` 及正文引用生成；附录、致谢仅在提供相应内容块时输出。
- 多个附录按其在源文档中的出现顺序输出。

## 匿名输出

```yaml
zufe-thesis:
  anonymous: true
```

本扩展比上游 `anony` 开关增加了身份清理：

- 使用匿名校名与标识；封面作者、学号、导师、学院、专业、班级和学校代码清空。
- 不输出声明/授权页、中英文扉页、致谢与封底。
- 移除 PDF 作者信息，关闭模板来源元数据；即使同时设置 `provenance: true`，匿名规则仍优先。

论文题目、正文、引用文献、图片及用户自行插入的 raw LaTeX 不会自动改写。匿名 PDF 的生成也不会删除 QMD、BibTeX 或 Git 历史中的个人信息；向评审交付时应检查所发送的文件本身。

## 元数据与高级覆盖

`provenance: false` 对应上游 `noprovenance`，用于关闭上游模板标记；它与匿名开关是不同用途，单独关闭来源标记不会隐藏作者。

用 `classoption` 与 `include-in-header` 调整 LaTeX 时，内容、页码和字体可能偏离上游基线。常规写作无需改动扩展内部文件。高级入口及原命令的对应关系见 [上游功能映射](upstream-compatibility.md)。
