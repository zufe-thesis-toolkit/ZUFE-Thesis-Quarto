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

- 扩展附带 `simhei.ttf`、`stkaiti.ttf`、`stsong.ttf`，用于原模板专用命令，无需安装到系统。
- 西文优先 Times New Roman，缺失时用 TeX Gyre Termes；隶书依次探测 LiSu、隶书、STLiti、华文隶书、Baoli SC，缺失时用捆绑黑体。
- Windows 未指定 `fontset=` 时检查 SimSun、SimHei、KaiTi、FangSong、Microsoft YaHei、Microsoft YaHei Bold、LiSu、YouYuan，任一缺失则为 ctex 选择 Fandol。完整 Windows 字体环境和其他平台保持原逻辑。
- `classoption: [fontset=fandol]` 等显式配置优先，扩展不会覆盖；选择的字体集须在本机可用。Python/R 及分析依赖也由论文项目管理。

## 升级

先保存论文的 Git 改动，再更新到最新 Release 并完整渲染：

```sh
quarto update extension https://github.com/SeraphinaGlacia/ZUFE-Thesis-Quarto/releases/latest/download/zufe-thesis.zip
```

也可传入已下载的 ZIP 路径。`@latest` 与不写版本都跟随 `main`，并不查找最新 Release。论文的 QMD、BibTeX 与 YAML 不会自动迁移；不要把个人内容写入扩展内部文件。

## 宏包预装（可选）

仓库提供手动运行的 `install-tex.sh`，适用于 macOS/Linux、TinyTeX/TeX Live/MacTeX。它读取同目录的 `tex-packages.txt`，先检查现有环境，只安装缺少的包；`tlmgr` 自动安装传递依赖。Quarto、整套 TeX 和系统字体不由该脚本安装。

在源码仓库根目录运行：

```sh
bash _extensions/zufe-thesis/install-tex.sh --check
bash _extensions/zufe-thesis/install-tex.sh --dry-run
bash _extensions/zufe-thesis/install-tex.sh
```

安装到论文项目后使用实际扩展路径；GitHub 仓库简写安装可能多一层 `SeraphinaGlacia/`。旧版安装包若没有脚本，可继续由 Quarto 渲染时按需补包；此脚本和清单需一同获取。

默认选择 Quarto 标准位置的 TinyTeX，其次选择 PATH 中的 TeX。可用 `--tex-bin "/实际路径/bin目录"` 指定；若 Quarto 应使用外部 TeX，设置 `latex-tinytex: false`。脚本只检查该目录的 XeLaTeX、Biber、`kpsewhich`，不会混用其他环境的命令。

遇到权限、镜像、年度版本不兼容或 Biber/BibLaTeX 版本问题时，按 `tlmgr` 原始提示处理；脚本不会自动 `sudo`、切换镜像或升级全部宏包。Windows 原生环境请在 TeX Live Manager 中安装同一清单；WSL 使用其自己的 Linux TeX 环境。预装完成后仍需实际渲染验证。

若提示 `tlmgr itself needs to be updated`，先在选定的 TeX 环境运行 `tlmgr update --self`，再重试脚本。系统 TeX 目录不可写时，使用自己有写入权限的 TinyTeX，或由管理员维护该环境。

若随后出现 `fmtutil: multiple commands found: byengine byhyphen`，说明基础工具版本不匹配。在同一环境执行 `tlmgr update texlive-scripts`，再运行 `fmtutil-sys --byfmt xelatex`，最后重试脚本。`--check` 也会检查 XeLaTeX 格式文件是否存在。

环境细节见 [Quarto PDF 引擎说明](https://quarto.org/docs/output-formats/pdf-engine.html)，实际构建与版式检查见 [验证记录](validation.md)。
