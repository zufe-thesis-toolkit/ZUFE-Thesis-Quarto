# 常见问题

先运行 `quarto --version`、`quarto check`；需要检查项目配置时运行 `quarto inspect index.qmd`。修正问题后完整执行 `quarto render index.qmd --to zufe-thesis-pdf`。

| 现象 | 处理方式 |
| --- | --- |
| 找不到 XeLaTeX / Biber | macOS 手动安装 BasicTeX/MacTeX 与 Homebrew Biber，见下文。 |
| 缺少 TeX 宏包 | macOS 运行扩展附带的 `install-tex.sh`，把必要宏包补到用户目录。默认渲染不会自动补包。 |
| `Invalid Date` | 使用 `date: "2026-06-01"` + `date-format: "YYYY年M月"`，或用 `zufe-thesis.date-cn` 填自由文本。 |
| 文献为空、引用问号 | 检查 `.bib` 路径与文献键，查看 Biber 首个错误；不要另加载 natbib 或重复配置 BibLaTeX。 |
| 缺字、跨系统分页不同 | 检查字体安装与日志。系统字体回退会改变字形和分页，需查看实际 PDF。 |
| 硕博的 `report-style` 无效 | 该选项仅用于本科；实践报告须设 `degree: bachelor`。 |
| 匿名稿仍有声明、扉页或 PDF 作者 | 与上游 v1.2.2 一致，不再增加清理逻辑；页面按学位类型输出，详见 [参数参考](options.md#匿名输出)。提交前检查最终文件。 |
| 新章节没有出现 | 把对应 include 加入 `index.qmd`，资源路径按入口组织，再渲染整篇。 |

## 字体与运行环境

- 扩展附带 `simhei.ttf`、`stkaiti.ttf`、`stsong.ttf`，用于原模板专用命令，无需安装到系统。
- 西文优先 Times New Roman，缺失时用 TeX Gyre Termes；隶书依次探测 LiSu、隶书、STLiti、华文隶书、Baoli SC，缺失时用捆绑黑体。
- 本项目仅支持 macOS。源码中保留的历史兼容分支不构成其他平台的支持或验证承诺。
- `classoption: [fontset=fandol]` 等显式配置优先，扩展不会覆盖；选择的字体集须在本机可用。Python/R 及分析依赖也由论文项目管理。

## 升级

先保存论文的 Git 改动，再更新到最新 Release 并完整渲染：

```sh
quarto update extension https://github.com/SeraphinaGlacia/ZUFE-Thesis-Quarto/releases/latest/download/zufe-thesis.zip
```

也可传入已下载的 ZIP 路径。`@latest` 与不写版本都跟随 `main`，并不查找最新 Release。论文的 QMD、BibTeX 与 YAML 不会自动迁移；不要把个人内容写入扩展内部文件。

更新扩展后，格式默认设置 `latex-tinytex: false` 和 `latex-auto-install: false`：使用 PATH 中的 TeX，渲染时不自动补包。旧项目需更新扩展才能获得这些默认值；项目或文档中显式覆盖的设置仍优先，对应环境由作者自行管理。

## macOS 环境检查与宏包补装

此脚本面向 macOS：BasicTeX/MacTeX 提供引擎，额外宏包由 `tlmgr --usermode` 管理，Biber 由 Homebrew 管理。先安装 [Homebrew](https://brew.sh/)，再手动准备缺少的基础软件；已有 MacTeX 可跳过 BasicTeX：

```sh
brew install --cask quarto
brew install --cask basictex
brew install biber
```

安装 BasicTeX 后重新打开终端，让 `/Library/TeX/texbin` 生效。脚本要求 PATH 中的 XeLaTeX 与选定 TeX 一致、Biber 与 Homebrew 安装一致；Quarto、Homebrew、TeX 引擎和 Biber 均由用户维护。

在论文项目或源码仓库根目录运行：

```sh
bash _extensions/zufe-thesis/install-tex.sh
```

脚本读取同目录的 `tex-packages.txt`，用 `kpsewhich` 查找实际生效的文件，认可系统宏包、用户宏包和手工放置的资源。缺失的必要宏包及依赖通过 `tlmgr --usermode --usertree` 安装到 `TEXMFHOME`（通常为 `~/Library/texmf`）；用户数据库不存在时会初始化。可选回退字体或兼容宏包只提示，启用相应功能时再补齐。

缺少 `xelatex.fmt` 或本次补装了宏包时，默认模式用 `fmtutil-user --byfmt xelatex` 生成用户格式，避免系统旧格式与用户新宏包不匹配。随后在临时目录试编译固定的中文、公式和 GB/T 7714 引用小样，检查 XeLaTeX 与 Biber 的实际配合，不读取论文源文件。成功后删除小样，失败时保留日志并显示路径；基础检查通过后仍需渲染整篇论文。

```sh
# 只检查并试编译，不安装、不联网；缺少必要宏包或格式文件时报错
bash _extensions/zufe-thesis/install-tex.sh --check
# 只列环境、缺项和拟执行命令，不安装、不试编译
bash _extensions/zufe-thesis/install-tex.sh --dry-run
```

安装器可重复运行，不升级已有软件、不提权、不切换镜像。遇到年度仓库、基础工具或 BibLaTeX/Biber 版本问题时，依据日志维护对应组件，再重试；不能仅凭两个程序都能输出版本号判断文献处理兼容。

若自行更新宏包后出现 `Mismatched LaTeX support files`，先运行 `fmtutil-user --byfmt xelatex` 更新用户格式，再重新检查。

自定义系统 TeX 可用 `--tex-bin "/实际路径/bin目录"`；正常渲染时也应让 PATH 指向同一引擎。脚本尊重 `TEXMFHOME`，该值须为单个绝对路径，不能指向系统 TeX 内部。

若扩展安装路径不同，请替换命令中的实际路径；GitHub 仓库简写安装可能多一层 `SeraphinaGlacia/`。旧版脚本的行为不同，升级时应一同更新脚本、清单及扩展配置。

本项目仅支持 macOS，不维护 Windows、Linux 或 WSL 的安装流程。清单包含包名、用途及资源探针，不能直接整体传给 `tlmgr install`。

macOS CI 的 TinyTeX 是临时 runner 内独立的渲染验证链，不是面向用户的推荐安装方案；安装器 mock 测试也不能代替真实 BasicTeX + Homebrew Biber 的冷启动验证。

环境细节见 [Quarto PDF 引擎说明](https://quarto.org/docs/output-formats/pdf-engine.html)，实际构建与版式检查见 [验证记录](validation.md)。
