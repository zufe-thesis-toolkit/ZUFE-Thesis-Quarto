# 依赖说明

> [!NOTE]
> 看不懂别瞎折腾，让 AI 帮你配置，或者直接采用 [Docker 方案](docker.md)。

使用 Docker 时由构建统一准备以下环境，直接在本机运行 Quarto 时需自行安装。扩展不会在本机安装工具、补宏包或下载字体。

## 一、本机工具与 TeX

| 依赖 | 要求 |
| --- | --- |
| Quarto | 1.10.18 或更新版本 |
| TeX | XeLaTeX、`kpsewhich`、下列宏包及 Latin Modern 字体；可用 TeX Live、MacTeX 等发行版 |
| Biber | 与所安装的 BibLaTeX 版本配套；参考文献使用 GB/T 7714—2015 |

精简 TeX 安装需补齐模板和常用 Quarto PDF 输出依赖，包管理器还会安装相应传递依赖：

```text
ctex zhnumber xecjk fontspec lm
geometry titlesec setspace graphics fancyhdr pdfpages booktabs multirow caption
pgf etoolbox hyperref xcolor tools amsmath amsfonts
biblatex logreq biblatex-gb7714-2015 xstring
algorithms algorithmicx float lipsum listings
iftex fancyvrb framed footnotehyper bookmark pdflscape babel babel-english
upquote unicode-math
```

额外 Quarto 功能可能需要 `fvextra`、`xurl` 等宏包。

> [!WARNING]
> 扩展默认关闭 TinyTeX 和自动补包；若自行使用 Quarto 管理的 TinyTeX，先安装它，再按 [Quarto PDF 引擎说明](https://quarto.org/docs/output-formats/pdf-engine.html)设置 `latex-tinytex: true` 与所需的 `latex-auto-install`。

## 二、字体与许可

> [!NOTE]
> Docker 用户无需自行准备字体，本地构建会自动安装。日常写作强烈建议采用本机方案，按下文手动配置已获得相应使用授权的字体。

模板使用以下原版字体，不建议替换为其他字族：

| 用途 | 必需字族 / 字形 | Docker 固定来源 |
| --- | --- | --- |
| 中文正文 | SimSun | 微软 Office 云字体服务 `fs.microsoft.com`，5.23 |
| 中文标题、摘要／封面、等宽内容 | SimHei、KaiTi、FangSong | 微软 Windows 字体服务 |
| 硕博封面类别 | LiSu | [wuhongyi/fonts 的固定提交](https://github.com/wuhongyi/fonts/blob/e8383f638f73a30263ad48511b13f10fb468bdc1/simli.ttf)，非微软官方来源 |
| 西文正文 | Times New Roman 常规、粗体、斜体、粗斜体 | 历史 corefonts `times32.exe` |
| 西文无衬线、代码、小型大写等 | Latin Modern | TeX Live 的 `lm` 包 |

不采用 Docker 方案时，需将有权使用的字体放入 `_extensions/zufe-thesis/zufe-quarto-assets/fonts/`（从 GitHub 安装时路径中可能多一层作者名），文件名如下：

```text
simsun.ttf（也支持 simsun.ttc）
simhei.ttf  simkai.ttf  simfang.ttf  simli.ttf
times.ttf   timesbd.ttf  timesi.ttf  timesbi.ttf
```

模板会优先读取这些文件，缺项时按原版字体名称查找系统字体，仍缺失则报错。Latin Modern 会由 TeX 提供。

> [!CAUTION]
> 更新扩展前备份自己放入的字体。因为 Quarto 扩展更新会清除自行放置的字体。

> [!CAUTION]
> 因版权要求，字体不随源码、扩展 ZIP 或公共基础镜像分发。本地构建的完整镜像及其构建缓存包含字体，**不应公开发布或分享**。公开下载不等于取得独立 Linux／容器使用许可，Docker 方案仅供用户个人学习环境配置所使用，该用途声明不替代字体授权。

## 三、检查与排错

```sh
quarto check
quarto render index.qmd --to zufe-thesis-pdf
```

- 缺字或分页不同先比较实际字体与镜像／工具版本；
- 引用问号或文献为空先检查 `.bib` 路径、文献键和 Biber 首个错误；
- 检查通过后仍需自行核对姓名、生僻字、封面和跨页内容等问题。
