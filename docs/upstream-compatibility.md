# 上游功能映射

本扩展固定适配 [sqsssq/ZUFE-Thesis v1.2.1](https://github.com/sqsssq/ZUFE-Thesis/tree/v1.2.1)，对应提交 `c77b62afe0884eb77bde6b1c85f14f60aa5d3f85`。原作者为石青（Qing Shi），后续由陈伟锋老师维护。适配以原模板的类、页面与示例为基线，不自行宣称其等同于学校当前所有院系的最新规范。

## 信息与选项

| 上游接口 | Quarto 接口 |
| --- | --- |
| class 选项 `bachelor` / `master` / `doctor` | `zufe-thesis.degree` |
| `\reportStyle` | `zufe-thesis.report-style`，`0/1/2`，仅本科生效 |
| class 选项 `anony` | `zufe-thesis.anonymous`，并增加下文的匿名清理 |
| class 选项 `noprovenance` | `zufe-thesis.provenance: false` |
| `\thesisTitle` | `title` |
| `\thesisTitleAbs` | `zufe-thesis.abstract-title`，省略时回退至 `title` |
| `\thesisTitleEN` | `zufe-thesis.title-en` |
| `\haveSub{}` | `zufe-thesis.subtitle-enabled: true` |
| `\thesisSubTitle` / `\thesisSubTitleEN` | `zufe-thesis.subtitle` / `subtitle-en` |
| `\deptName` / `\majorName` | `zufe-thesis.department` / `major` |
| `\yourName` | `author` |
| `\yourStudentID` | `zufe-thesis.student-id` |
| `\mentorName` / `\className` | `zufe-thesis.supervisor` / `class` |
| `\Today` / `\TodayEN` | `date` + `date-format`（自由文本可用 `zufe-thesis.date-cn`） / `zufe-thesis.date-en` |
| `\abstractCN` / `\abstractEN` | `.abstract-cn` / `.abstract-en` 内容块 |
| `\keywordsCN` / `\keywordsEN` | `zufe-thesis.keywords-cn` / `keywords-en` |
| `\addbibresource` | 标准 `bibliography` 字段 |
| 其他传递至 `ctexbook` 的 class 选项 | 标准 `classoption` 高级入口 |

## 内容与排版能力

| 上游能力 | 扩展中的使用方式 |
| --- | --- |
| 按学位切换封面、声明、扉页、封底 | 根据 `degree` 自动编排 |
| 本科实践报告的封面、页眉与省略规则 | 根据 `report-style` 自动编排 |
| 中文、英文摘要及关键词 | QMD 内容块与 YAML；保留上游双语摘要布局 |
| 目录、罗马页码与正文阿拉伯页码 | 模板自动生成，不要求作者手动调用页码命令 |
| 章、节、小节及目录 | 普通 Markdown 标题与 Quarto 交叉引用 |
| 图片、图注、表格、表注、公式、脚注 | 标准 Quarto/Pandoc 语法；复杂情形可用 raw LaTeX |
| GB/T 7714—2015 参考文献 | `.bib` + `@key`，BibLaTeX/Biber 编译 |
| 可选、多份附录 | 一个或多个 `.thesis-appendix` 内容块 |
| 致谢 | `.acknowledgements` 内容块；保留模式控制 |
| `breakablealgorithm` / `algorithmic` | raw LaTeX 块保留原环境 |
| `listings` 的 Python、Java、C++ 样式 | 可通过 raw LaTeX 使用上游命名样式；普通代码块沿用 Quarto 能力 |
| `\mystsong`、`\mystkaiti`、`\xihei`、`\lishu` | 原命令保留，按需在 raw LaTeX 使用 |
| 初号至八号等字号命令 | 原命令保留；正文常规字号由模板控制 |
| `\unnumchapter`、封面字段及页面入口命令 | 原命令保留为高级接口；常规页面由扩展生成 |

“保留上游能力”包含这些高级 raw LaTeX 入口，不意味着为每一个低层 TeX 宏另造一套 Markdown 语法。新增页面与论文计算流程仍可使用 Quarto 的正常功能。

## 有意差异

- **写作入口**：从 `main.tex` / `chapters/*.tex` 变为 `index.qmd` / `article/*.qmd`。多个文件通过 includes 合为一篇文档；本扩展没有创建新的 Quarto project type。
- **内容与排版分离**：封面字段在 YAML，章节、摘要、附录、致谢在 QMD，模板内部资源随扩展更新。
- **日期**：标准 `date` 服从 Quarto 日期解析；`date-cn` 保留上游中文日期可填写任意文本的能力。
- **匿名输出**：上游 `anony` 主要替换学校名称及标识，仍可能保留学院、专业、学校代码、封底或致谢等身份线索。该行为已在上游 v1.2.1 的实际 `master,anony` PDF 中复现，并反馈至 [上游 Issue #6](https://github.com/sqsssq/ZUFE-Thesis/issues/6)。本扩展额外清空封面身份字段，省略声明、扉页、封底和致谢，并清理 PDF 作者及来源元数据。正文不自动脱敏。
- **资源定位**：适配类命名为 `zufe-quarto.cls`，字体和页面图片放在专用的 `zufe-quarto-assets/` 下，避免覆盖论文项目已有的 `fonts/`、`misc/` 等目录；用户无需照搬上游根目录树。
- **参数校验**：无效学位、报告类型等在适配层报错，以便定位 YAML 问题。

其余可见排版以原模板为基线；Quarto 自动生成的表格、代码、引用等内容仍需要验证其与模板的结合效果。

## 继承的边界

上游 `doctor` 的封面、声明、扉页、封底及图片目前以硕士资源占位，仅替换博士称谓。此边界保留在本扩展中。

Times New Roman、隶书的选择仍沿用上游系统探测和回退，因此三平台成功编译不等于所有平台逐像素一致。具体字体及其来源见 [字体说明](fonts-and-licenses.md)。
