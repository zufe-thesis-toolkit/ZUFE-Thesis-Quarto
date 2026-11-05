# 字体设置

## 一、选择规则

渲染自动读取扩展内的 `fonts.lock.json`，无需另外开启。默认字体目录为 `_extensions/zufe-thesis/zufe-quarto-assets/fonts/`，下文简称 `fonts/`。使用 GitHub 简写安装时，扩展目录为 `_extensions/SeraphinaGlacia/zufe-thesis/`，本页命令和目录应相应增加用户名这一层。

1. 先查扩展资源目录 `fonts/` 内的静态 TTF、OTF、TTC 文件（含子目录）；不支持可变字体。
2. 对目录中缺少的字体，查询系统字体、Office 的本地字体文件与 TeX 字体树。
3. 只接受清单指定的字族与字形，仍缺失就报错。不会改用华文字体、Fandol 或其他近似字体。

识别依据是字体文件内部的 PostScript 字形名称，例如 `SimHei`，不是“黑体”这种宽泛分类，也不是文件名。TTC 中的目标字形会自动定位。同字族不同版本均可使用，**不读取、记录或校验版本和哈希**。

系统查询使用 macOS CoreText、Windows 系统／用户字体注册表、Linux Fontconfig（`fc-list`），并通过 `kpsewhich` 查询 TeX 字体。macOS、Windows 也检查标准系统／用户字体目录。没有系统查询工具时仍可直接使用 `fonts/`。

macOS 的 Office 除默认安装位置外，也通过 Spotlight 定位已索引的应用。两平台会补查 Office 已下载的 `FontCache/4/CloudFonts/`，只读取普通字体文件，不读取预览字体、不触发下载。应用私有目录可能随版本变化，未索引或不在已知位置的字体可用下方 `font-dir` 显式指定。

WPS 云字体不作为外部排版的自动来源；其官方说明限定云字体在 WPS 内使用。通过系统正常安装的字体仍会被查询，WPS 菜单中出现字体不代表 TeX 能使用它。[WPS 字体说明](https://help.wps.com/c/wps-docs-editing-collaboration/2104742021369024513-wps-docs-font-and-font-size-feature-guide?entry=category)

清单的 `file` 是优先文件名，也是系统查询提示；文件改名后仍可通过内部名称识别。若约定文件名实际装了其他字族，会明确报错。同名候选有多个时，先选约定文件名，再按完整路径排序。

## 二、准备字体

安装后已提供 `fonts/` 目录，其中的空 `.gitkeep` 只用于保留目录。将自己有权使用的完整字体文件放入其中，或在系统中安装相同字族。目录内容默认不进入 Git 提交与发行包，仅保留 `.gitkeep`。

| 模板角色 | 指定字族／字形 | 常见文件名 |
| --- | --- | --- |
| 中文正文、宋体命令、本科封面信息、目录条目 | SimSun | `simsun.ttc` |
| 本科题目、硕博中文扉页题目、声明／摘要／章节标题、黑体命令 | SimHei | `simhei.ttf` |
| 本科副标题、硕博封面题目与字段值、中文摘要、楷体命令 | KaiTi | `kaiti.ttf` |
| 仿宋命令、中文等宽字体 | FangSong | `fangsong.ttf` |
| 硕博封面的学位论文类别、隶书命令 | LiSu | `simli.ttf` |
| 英文与数字 | Times New Roman 的常规、粗体、斜体、粗斜体 | `times.ttf`、`timesbd.ttf`、`timesi.ttf`、`timesbi.ttf` |
| 无衬线与代码中的西文字体 | Latin Modern Sans / Mono | 清单列出的 `lmsans*.otf`、`lmmono*.otf`、`lmromancaps*.otf`，由 TeX Live 的 `lm` 包提供 |

中文合成粗体、斜体沿用模板的 `AutoFakeBold`、`AutoFakeSlant`；Latin Modern 的字号分段和字形沿用 LaTeX 默认定义，不额外合成西文粗体。原生倾斜体和小型大写也使用对应的 Latin Modern 字形。

数学字体仍由模板原有的 TeX 数学配置提供，用户插入的 PDF、图片也可能自带字体。

缺字时按来源补齐，无需把整套字体随扩展分发：

- **Latin Modern**：由 TeX Live／MiKTeX 的 `lm` 包提供，项目的 macOS 安装脚本会检查并补装。
- **Windows 的 SimHei、KaiTi、FangSong**：可安装系统的“简体中文补充字体”；这项组件不包含 LiSu。[微软安装说明](https://learn.microsoft.com/en-us/windows/deployment/windows-missing-fonts)
- **其他缺项**：准备有权使用的匹配文件，安装到系统或放入 `fonts/`；也可将 `font-dir` 指向已有字体目录。检查器会重新核验内部名称，不会从不明网站自动下载。

> [!CAUTION]
> **更新或移除扩展前，先备份 `fonts/`。** 实测 Quarto 的扩展更新会替换扩展目录并删除自行放入的字体，更新完成后需将备份放回。字体原件应另存一份。

## 三、使用与报告

正常渲染命令不变：

```sh
quarto render index.qmd --to zufe-thesis-pdf
```

需要 Python 3.10+，没有额外 Python 包依赖。每次准备会在 `.quarto/zufe-fonts/run-*/` 生成独立字体副本、`fonts.tex` 和 `fonts.used.json`，记录实际字形、源文件、TTC 序号与来源。后续准备不会改写此前的副本；`.quarto/fonts.used.json` 兼容保留为最近一次准备结果。Quarto 还会按原有资源复制机制生成 `zufe-quarto-assets/`；这两处都可清理。子目录入口的报告位于该入口旁的 `.quarto/`，字体目录始终相对于扩展自身定位，不受入口 QMD 位置影响。

生成目录自带 Git 忽略规则，扩展资源目录也忽略其下 `fonts/`；请保留这些规则，不要强制提交私有字体。

只准备和检查字体、不运行 TeX，可执行：

```sh
python3 _extensions/zufe-thesis/font_lock.py check
```

此处通过仅表示字体已准备好。渲染完成后，可用 Poppler 的 `pdffonts` 检查实际 PDF（macOS 缺少时运行 `brew install poppler`）：

```sh
python3 _extensions/zufe-thesis/font_lock.py audit --pdf _output/index.pdf
```

某个目录、注册表记录或查询工具失败时，会继续检查其他来源。终端与报告的 `discovery_warnings` 会记录扫描故障，`missing` 列出仍未匹配的字形；有扫描故障时，不能把缺项理解为“整台电脑确定没有这个字体”。即使存在警告，只要全部字形已从其他来源核验成功，仍可渲染。

同一项目内的 Quarto 渲染应依次执行；其项目数据库不支持并行启动多个 `quarto render`。生成多篇文档后，使用各自生成 TeX 中 `\zufeLockedFonts` 所指目录里的报告，通过 `--report 路径/fonts.used.json` 审计；默认报告只对应最后一次准备。自定义报告须为 `.json`，不能覆盖其他工具的文件。

报告核对整份 PDF 的字体名称与嵌入状态，分别列出清单字体、TeX 数学字体与额外字体；额外字体标记为 `review_required`，命令返回非零，需要人工确认。PDF 未嵌入字体时检查失败。

若需自定义目录或清单，可在入口 QMD 的 YAML 中填写：

```yaml
zufe-thesis:
  font-dir: /path/to/private-fonts
  # font-lock: my-fonts.lock.json
```

渲染时，显式相对路径按入口 QMD 所在目录解析，也可使用绝对路径。`ZUFE_FONT_DIR`／`ZUFE_FONT_LOCK` 分别覆盖 YAML 中的目录／清单；`ZUFE_FONT_PYTHON` 指定执行加载器的 Python。

清单仅保留三类字段：`schema_version: 2`、`fonts`（内部字形名与文件提示）和 `roles`（中文角色、英文各字形及必要字号分段）。字体 ID 不能仅大小写不同，也不能使用 Windows 保留文件名。

> [!WARNING]
> 保证范围：指定字族一致，不承诺不同字体版本、TeX 环境下逐像素一致。字体名核验通过后仍需检查封面、声明、摘要、目录、章节和正文的实际表现。
