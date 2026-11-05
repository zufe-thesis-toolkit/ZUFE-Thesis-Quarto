# 常见问题

先运行 `quarto check`；配置问题用 `quarto inspect index.qmd` 定位。修正后完整执行 `quarto render index.qmd --to zufe-thesis-pdf`。

| 现象 | 处理方式 |
| --- | --- |
| 找不到 XeLaTeX / Biber，或缺少宏包 | 按 [快速开始](../README.md#一快速开始) 准备环境；推荐 macOS 方案可使用下方脚本，其他方案自行管理依赖。 |
| `Invalid Date` | 使用 `date: "2026-06-01"` + `date-format: "YYYY年M月"`，自由文本填 `zufe-thesis.date-cn`。 |
| 文献为空、引用问号 | 检查 `.bib` 路径与文献键，查看 Biber 首个错误，确认 BibLaTeX/Biber 版本兼容；不要重复加载 natbib 或 BibLaTeX。 |
| 缺字、分页不同 | 查看 `.quarto/fonts.used.json` 的实际字族和来源。缺少字体时补入 `fonts/` 或安装同字族；不使用其他字族回退。不同版本仍可能有字形、换行差异。 |
| 硕博的 `report-style` 无效 | 该选项仅用于本科；实践报告须设 `degree: bachelor`。 |
| 匿名稿仍有声明、扉页 | 这些页面按文档类型保留，详见 [匿名输出](options.md#匿名输出)；作者字段和 PDF 作者属性的处理也见该说明。 |
| 新章节没有出现 | 在 `index.qmd` 加入对应 include，资源路径按入口组织，再渲染整篇。 |

## macOS 环境检查与宏包补装

`install-tex.sh` 面向系统 BasicTeX/MacTeX + 用户宏包目录 + Homebrew Biber。以下路径对应 Release ZIP 安装；GitHub 简写安装需改为 `_extensions/SeraphinaGlacia/zufe-thesis/`。在论文项目根目录运行：

```bash
bash _extensions/zufe-thesis/install-tex.sh           # 补齐必要宏包并试编译
bash _extensions/zufe-thesis/install-tex.sh --check   # 只检查、试编译，不安装
bash _extensions/zufe-thesis/install-tex.sh --dry-run # 只列出缺项和拟执行命令
```

脚本通过 `kpsewhich` 检查实际资源，以 `tlmgr --usermode` 补装到 `TEXMFHOME`（通常为 `~/Library/texmf`），必要时生成用户 XeLaTeX 格式，再使用扩展的字体清单试编译中文、公式和文献。缺少字体时停止并列出缺项，不使用 CTeX 自动选字替代。宏包供同一用户的项目共用，不装进论文目录；可选依赖只提示。

脚本不安装或升级 Quarto、TeX 发行版与 Homebrew Biber，不提权、不切换镜像、不下载字体。需要 Python 3.10+；独立字体目录／清单可通过 `ZUFE_FONT_DIR`／`ZUFE_FONT_LOCK` 指定。`--check` 不联网；失败时保留日志并显示路径。基础检查通过后仍需渲染整篇论文。

若路径不一致，确认 PATH 中 XeLaTeX 属于所选系统 TeX，Biber 来自 Homebrew。自定义系统 TeX 可用 `--tex-bin "/实际路径/bin目录"`；`TEXMFHOME` 须为系统 TeX 之外的单个绝对路径。使用 TinyTeX 或其他安装方案时跳过此脚本，配置见 [快速开始](../README.md#一快速开始)。

自行更新宏包后若出现 `Mismatched LaTeX support files`，运行 `fmtutil-user --byfmt xelatex` 更新用户格式。年度仓库或版本兼容问题按日志维护对应组件。

## 更新扩展

先保存论文改动，并把实际扩展目录内的 `fonts/` 备份到扩展目录之外。**Quarto 更新会替换扩展并删除其中的自备字体。** 更新后放回字体，再完整渲染：

```sh
quarto update extension https://github.com/SeraphinaGlacia/ZUFE-Thesis-Quarto/releases/latest/download/zufe-thesis.zip
```

也可使用已下载 ZIP 的路径。`@latest` 与省略版本均跟随 `main`，不代表最新 Release。更新会替换扩展内部文件，个人设置应写在 `_quarto.yml` 或文档 YAML 中；论文内容和配置不会自动迁移。
