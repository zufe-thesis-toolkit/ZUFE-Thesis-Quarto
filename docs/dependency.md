# 依赖说明

本机导出 PDF 需自行安装工具、宏包和字体。使用 [Docker](docker.md) 时由镜像统一准备。只导出 Word 可直接查看 [Word 环境要求](docx.md#二环境要求)。

## 一、本机工具与 TeX

### 1.1 工具版本

| 依赖 | 要求 |
| --- | --- |
| Quarto | 1.10.18 或更新版本 |
| TeX | XeLaTeX、`kpsewhich`、下列宏包和 Latin Modern 字体，可用 TeX Live 或 MacTeX |
| Biber | 与 BibLaTeX 版本配套，文献按 GB/T 7714—2015 排版 |

### 1.2 宏包

精简安装需补齐以下宏包。包管理器会同时安装它们依赖的其他包。

```text
ctex zhnumber xecjk fontspec lm
geometry titlesec setspace graphics fancyhdr eso-pic booktabs multirow caption
pgf etoolbox hyperref xcolor tools amsmath amsfonts
biblatex logreq biblatex-gb7714-2015 xstring
algorithms algorithmicx float lipsum listings
iftex fancyvrb framed footnotehyper bookmark pdflscape babel babel-english
upquote unicode-math
```

其他 Quarto 功能可能还需要 `fvextra`、`xurl` 等宏包。

> [!WARNING]
> 扩展默认关闭 TinyTeX 和自动补包。如需使用 Quarto 管理的 TinyTeX，请先安装，再按 [PDF 引擎说明](https://quarto.org/docs/output-formats/pdf-engine.html)设置 `latex-tinytex: true`，并按需开启 `latex-auto-install`。

## 二、字体与许可

### 2.1 字体来源

| 用途 | 必需字族 / 字形 | Docker 固定来源 |
| --- | --- | --- |
| 中文正文 | SimSun | 微软 Office 云字体服务 `fs.microsoft.com`，5.23 |
| 中文标题、摘要／封面、等宽内容 | SimHei、KaiTi、FangSong | 微软 Windows 字体服务 |
| 硕博封面类别 | LiSu | [wuhongyi/fonts 的固定提交](https://github.com/wuhongyi/fonts/blob/e8383f638f73a30263ad48511b13f10fb468bdc1/simli.ttf)，非微软官方来源 |
| 西文正文 | Times New Roman 常规、粗体、斜体、粗斜体 | 历史 corefonts `times32.exe` |
| 西文无衬线、代码、小型大写等 | Latin Modern | TeX Live 的 `lm` 包 |

Docker 安装隶书时优先直连 GitHub。遇到网络错误或下载中断，按 **GitHub → GHFast → GitHub → GHFast** 的顺序尝试，四次共用 4 分钟。其他字体仍从原地址下载，最多尝试三次。

两条线路使用同一版本和校验值。校验失败或无法写入本地文件时，脚本会停止该文件的下载。若提示 `Cannot write`，请按报错路径检查 Docker 可用空间和写入权限。

> [!CAUTION]
> 指定字体不随源码、扩展 ZIP 或公共基础镜像分发。请勿发布或分享含字体的本地镜像、归档和构建缓存。Docker 配置仅供个人学习使用，仍需确认 Linux 或容器环境的字体授权。

### 2.2 本机字体

将获授权的字体放入 `_extensions/zufe-thesis/pdf/zufe-quarto-assets/fonts/`。从 GitHub 安装时，`_extensions/` 下可能多一层作者目录。

```text
simsun.ttf（也支持 simsun.ttc）
simhei.ttf  simkai.ttf  simfang.ttf  simli.ttf
times.ttf   timesbd.ttf  timesi.ttf  timesbi.ttf
```

模板优先读取这些文件，缺项时按原字体名查找系统字体，仍找不到则报错。Latin Modern 由 TeX 提供。

切换字体后，入口文件旁可能仍有旧副本。若看到 `[ZUFE-FONTS]`，请按[项目字体排查说明](docker.md#五切换到-docker-后仍在用旧字体)核对原件和副本。

> [!IMPORTANT]
> 更新扩展会清除自行放入的字体，请先备份。

## 三、检查与排错

```sh
quarto check
quarto render index.qmd --to zufe-thesis-pdf
```

- 缺字或分页不同，先比较实际字体、镜像和工具版本。
- 引用显示问号或文献表为空，检查 `.bib` 路径、文献键和 Biber 的首条错误。
- 渲染成功后，核对姓名、生僻字、封面与跨页内容。
