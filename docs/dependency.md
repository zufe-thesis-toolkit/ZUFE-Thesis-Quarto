# 依赖说明

使用 [Docker](docker.md) 时由构建统一准备以下环境；直接在本机运行 Quarto 时需自行安装。扩展不在本机安装工具、补宏包或下载字体。

## 本机工具与 TeX

| 依赖 | 要求 |
| --- | --- |
| Quarto | 1.10.18 或更新版本 |
| TeX | XeLaTeX、`kpsewhich`、下列宏包及 Latin Modern 字体；可用 TeX Live、MacTeX 等发行版 |
| Biber | 与所安装的 BibLaTeX 版本配套；参考文献使用 GB/T 7714—2015 |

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

模板使用以下原版字体，不自动替换为其他字族，也不能通过 `mainfont` 或 `classoption: fontset=…` 覆盖。

| 用途 | 必需字族 / 字形 | Docker 固定来源 |
| --- | --- | --- |
| 中文正文 | SimSun | 微软 Office 云字体服务 `fs.microsoft.com`，5.23 |
| 中文标题、摘要／封面、等宽内容 | SimHei、KaiTi、FangSong | 微软 Windows 字体服务 |
| 硕博封面类别 | LiSu | [wuhongyi/fonts 的固定提交](https://github.com/wuhongyi/fonts/blob/e8383f638f73a30263ad48511b13f10fb468bdc1/simli.ttf)，非微软官方来源 |
| 西文正文 | Times New Roman 常规、粗体、斜体、粗斜体 | 历史 corefonts `times32.exe` |
| 西文无衬线、代码、小型大写等 | Latin Modern | TeX Live 的 `lm` 包 |

Docker 的六个下载共 60,061,768 字节，URL、版本、大小和 SHA-256 见[来源清单](../.docker/fonts/sources.json)。中文使用合成粗体／斜体，Times 使用四个真实字形。同名字体的不同版本可能影响排版。

本机将有权使用的字体放入 `_extensions/zufe-thesis/zufe-quarto-assets/fonts/`（从 GitHub 安装时路径中可能多一层作者名），文件名如下：

```text
simsun.ttf（也支持 simsun.ttc）
simhei.ttf  simkai.ttf  simfang.ttf  simli.ttf
times.ttf   timesbd.ttf  timesi.ttf  timesbi.ttf
```

模板优先读取这些文件，缺项时按原版字体名称查找系统字体，仍缺失则报错。Latin Modern 由 TeX 提供。无需 Python、字体配置或额外准备命令；更新扩展前备份自己放入的字体。Docker 用户无需放文件，镜像已经安装好。

字体不随源码或扩展 ZIP 分发；Docker 构建出的镜像和构建缓存包含字体，不应公开发布或分享。**公开下载不等于取得独立 Linux 使用许可，指定中文字体授权未核实。** 参见[微软字体 FAQ](https://learn.microsoft.com/en-us/typography/fonts/font-faq)和 [Office 云字体说明](https://support.microsoft.com/en-us/office/fonts/cloud-fonts-in-office)。Times 历史包的[原包 EULA](../.docker/fonts/licenses/corefonts.txt)允许无限安装与使用，仍需遵守不改名、不修改和再分发条件；它不覆盖中文字体或现代 Office 版本。[许可提取记录](../.docker/fonts/README.md#license-notice)保留原文核验信息。

## 检查与排错

```sh
quarto check
quarto render index.qmd --to zufe-thesis-pdf
```

缺字或分页不同先比较实际字体与镜像／工具版本；引用问号或文献为空先检查 `.bib` 路径、文献键和 Biber 首个错误。不要重复加载 natbib、BibLaTeX 或手写参考文献标题。检查通过后仍需目视核对姓名、生僻字、封面和跨页内容。
