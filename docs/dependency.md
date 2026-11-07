# 依赖说明

使用 [Docker](docker.md) 时由构建统一准备以下环境；直接在本机运行 Quarto 时需自行安装。扩展不在本机安装工具、补宏包或下载字体。

## 本机工具与 TeX

| 依赖 | 要求 |
| --- | --- |
| Quarto | 1.10.18 或更新版本 |
| TeX | XeLaTeX、`kpsewhich`、下列宏包及 Latin Modern 字体；可用 TeX Live、MacTeX 等发行版 |
| Biber | 与所安装的 BibLaTeX 版本配套；参考文献使用 GB/T 7714—2015 |
| Python | 3.10+，默认命令 `python3`；可用 `ZUFE_FONT_PYTHON` 指定解释器，只用标准库，无需额外 pip 包 |
| 字体发现与审计 | 可用 Fontconfig 的 `fc-list` 查找字体，也可显式配置字体目录；PDF 字体审计另需 Poppler 的 `pdffonts` |

精简 TeX 安装需补齐模板和常用 Quarto PDF 输出依赖；包管理器还会安装相应传递依赖：

```text
ctex zhnumber xecjk fontspec lm
geometry titlesec setspace graphics fancyhdr pdfpages booktabs multirow caption
pgf etoolbox hyperref xcolor tools amsmath amsfonts
biblatex logreq biblatex-gb7714-2015 xstring
algorithms algorithmicx float lipsum listings
iftex fancyvrb framed footnotehyper bookmark pdflscape babel babel-english
upquote unicode-math
```

额外 Quarto 功能可能需要 `fvextra`、`xurl` 等宏包。不要只升级 Biber 或 BibLaTeX 中的一项。扩展默认关闭 TinyTeX 和自动补包；若自行使用 Quarto 管理的 TinyTeX，先安装它，再按 [Quarto PDF 引擎说明](https://quarto.org/docs/output-formats/pdf-engine.html)设置 `latex-tinytex: true` 与所需的 `latex-auto-install`。

## 字体与许可

必须具有以下原版字体；扩展核对内部字形名称，不接受思源、Fandol、TeX Gyre 等替换，也不能通过 `mainfont` 或 `classoption: fontset=…` 覆盖。

| 用途 | 必需字族 / 字形 | Docker 固定来源 |
| --- | --- | --- |
| 中文正文 | SimSun | 微软 Office 云字体服务 `fs.microsoft.com`，5.23 |
| 中文标题、摘要／封面、等宽内容 | SimHei、KaiTi、FangSong | 微软 Windows 字体服务 |
| 硕博封面类别 | LiSu | [wuhongyi/fonts 的固定提交](https://github.com/wuhongyi/fonts/blob/e8383f638f73a30263ad48511b13f10fb468bdc1/simli.ttf)，非微软官方来源 |
| 西文正文 | Times New Roman 常规、粗体、斜体、粗斜体 | 历史 corefonts `times32.exe` |
| 西文无衬线、代码、小型大写等 | Latin Modern 的 23 个字形 | TeX Live 的 `lm` 包 |

Docker 的六个下载共 60,061,768 字节，URL、版本、大小和 SHA-256 见[来源清单](../.docker/fonts/sources.json)。中文使用合成粗体／斜体，Times 使用四个真实字形；同名字体也可能存在版本差异，复现时需保留实际文件及其清单。

本机需自行准备有权使用的字体文件，并在项目 YAML 中指向目录；默认 `/fonts` 主要用于 Docker：

```yaml
zufe-thesis:
  font-dir: /absolute/path/to/fonts
```

`ZUFE_FONT_DIR` 优先于 YAML。缺项会通过 Fontconfig 和 TeX Live 查找，仍缺失则报错；不会扫描 Office 私有字体目录，也不会静默替换。所有学位类型都检查上述字形。

字体不随源码或扩展 ZIP 分发；Docker 构建出的镜像和构建缓存包含字体，不应公开发布或分享。**公开下载不等于取得独立 Linux 使用许可，指定中文字体授权未核实。** 参见[微软字体 FAQ](https://learn.microsoft.com/en-us/typography/fonts/font-faq)和 [Office 云字体说明](https://support.microsoft.com/en-us/office/fonts/cloud-fonts-in-office)。Times 历史包的[原包 EULA](../.docker/fonts/licenses/corefonts.txt)允许无限安装与使用，仍需遵守不改名、不修改和再分发条件；它不覆盖中文字体或现代 Office 版本。[许可提取记录](../.docker/fonts/README.md#license-notice)保留原文核验信息。

## 检查与排错

```sh
quarto check
python3 _extensions/zufe-thesis/fonts.py check --font-dir /absolute/path/to/fonts
quarto render index.qmd --to zufe-thesis-pdf
python3 _extensions/zufe-thesis/fonts.py audit --pdf _output/index.pdf
```

字体检查会生成 `.quarto/fonts.used.json` 与渲染副本 `.quarto/zufe-fonts/`，不要公开发布这些缓存。Docker 内另可用 `zufe-fonts verify` 核验镜像字体的文件哈希、字形身份及清单。

缺字或分页不同先比较实际字体与镜像／工具版本；引用问号或文献为空先检查 `.bib` 路径、文献键和 Biber 首个错误。不要重复加载 natbib、BibLaTeX 或手写参考文献标题。检查通过后仍需目视核对姓名、生僻字、封面和跨页内容。
