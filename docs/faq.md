# 常见问题

先运行 `quarto --version`、`quarto check`；需要检查项目配置时运行 `quarto inspect index.qmd`。修正问题后完整执行 `quarto render index.qmd --to zufe-thesis-pdf`。

| 现象 | 处理方式 |
| --- | --- |
| 找不到 XeLaTeX / Biber | 安装 TinyTeX：`quarto install tinytex`；已有 TeX Live/MacTeX 可复用。扩展不会代装 TeX。 |
| 缺少 TeX 宏包 | 联网重新渲染，Quarto 可通过 `tlmgr` 补包；年度仓库不兼容时更新对应 TeX 环境。 |
| `Invalid Date` | 使用 `date: "2026-06-01"` + `date-format: "YYYY年M月"`，或用 `zufe-thesis.date-cn` 填自由文本。 |
| 文献为空、引用问号 | 检查 `.bib` 路径与文献键，查看 Biber 首个错误；不要另加载 natbib 或重复配置 BibLaTeX。 |
| Windows 提示 `using Fandol` | 系统中文字体不完整，已自动回退；属于正常提示，规则见下。 |
| 缺字、跨系统分页不同 | 检查字体安装与日志。系统字体回退会改变字形和分页，需查看实际 PDF。 |
| 硕博的 `report-style` 无效 | 该选项仅用于本科；实践报告须设 `degree: bachelor`。 |
| 匿名稿缺少声明、扉页等 | 按匿名规则省略，详见 [参数参考](options.md#匿名输出)。正文仍需自行检查。 |
| 新章节没有出现 | 把对应 include 加入 `index.qmd`，资源路径按入口组织，再渲染整篇。 |

## 字体与运行环境

- 当前私有版包含 `simhei.ttf`、`stkaiti.ttf`、`stsong.ttf`，用于原模板专用命令。尚未核实其原始字体再分发授权；私有发布不构成授权，公开发行前必须移除或取得明确许可。见 [LICENSE.fonts](../_extensions/zufe-thesis/LICENSE.fonts)。
- 西文优先 Times New Roman，缺失时用 TeX Gyre Termes；隶书依次探测 LiSu、隶书、STLiti、华文隶书、Baoli SC，缺失时用捆绑黑体。
- Windows 未指定 `fontset=` 时检查 SimSun、SimHei、KaiTi、FangSong、Microsoft YaHei、Microsoft YaHei Bold、LiSu、YouYuan，任一缺失则为 ctex 选择 Fandol。完整 Windows 字体环境和其他平台保持原逻辑。
- `classoption: [fontset=fandol]` 等显式配置优先，扩展不会覆盖；选择的字体集须在本机可用。Python/R 及分析依赖也由论文项目管理。

## 升级

先保存论文的 Git 改动，再从私有 Release 下载新版本 ZIP，在论文根目录运行 `quarto update extension /实际路径/新版本.zip` 并完整渲染。论文的 QMD、BibTeX 与 YAML 不会自动迁移；不要把个人内容写入扩展内部文件。

环境细节见 [Quarto PDF 引擎说明](https://quarto.org/docs/output-formats/pdf-engine.html)，实际构建与版式检查见 [验证记录](validation.md)。
