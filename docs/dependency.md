# 依赖说明

本机导出 PDF 只需 **Quarto 1.10.18+ 和字体**。使用 [Docker](docker.md) 时镜像已备齐。只导出 Word 请看 [Word 环境要求](docx.md#二环境要求)。

## 一、本机工具

安装 [Quarto](https://quarto.org/docs/get-started/)。扩展使用 [Quarto 内置的 Typst](https://quarto.org/docs/output-formats/typst.html)，无需另装编译器、TeX 宏包或 Biber。示例使用 Quarto 1.10.18 和 Typst 0.15.1。

```sh
quarto --version
quarto typst --version
```

## 二、字体与许可

### 2.1 字体来源

| 用途 | 字体 | Docker 来源 |
| --- | --- | --- |
| 中文正文 | SimSun | 微软 Office 云字体 5.23 |
| 标题、摘要、封面与代码 | SimHei、KaiTi、FangSong | 微软 Windows 字体服务 |
| 硕博封面类别 | LiSu | [wuhongyi/fonts 固定版本](https://github.com/wuhongyi/fonts/blob/e8383f638f73a30263ad48511b13f10fb468bdc1/simli.ttf)，非微软官方来源 |
| 西文正文 | Times New Roman 常规、粗体、斜体、粗斜体 | 历史 corefonts `times32.exe` |
| 公式、无衬线、代码 | [Latin Modern Math](https://ctan.org/pkg/lm-math)、[Latin Modern Sans、Mono 9 和 Mono 12](https://ctan.org/pkg/lm) | Debian `fonts-lmodern` |

> [!CAUTION]
> 中文字体和 Times New Roman 不随源码、安装包或公共基础镜像分发。Docker 自动安装仅供个人学习，请确认所用环境的字体授权，勿分享含这些字体的本地镜像或构建缓存。

### 2.2 本机字体

将获授权的字体安装到系统，或放入 `_extensions/zufe-thesis/pdf/zufe-quarto-assets/fonts/`。从 GitHub 安装时，`_extensions/` 下可能多一层作者目录。项目字体优先，更新扩展前请备份。

```text
simsun.ttf（也支持 simsun.ttc）  simhei.ttf  simkai.ttf  simfang.ttf  simli.ttf
times.ttf  timesbd.ttf  timesi.ttf  timesbi.ttf
latinmodern-math.otf  lmsans10-regular.otf  lmmono9-regular.otf  lmmono12-regular.otf
```

## 三、检查与排错

在项目根目录运行以下命令。若扩展路径不同，请相应替换。

```sh
quarto typst fonts --font-path _extensions/zufe-thesis/pdf/zufe-quarto-assets/fonts
quarto render index.qmd --to zufe-thesis-pdf
```

- **缺字或分页不同**时，先核对字族与工具版本。遇到 `[ZUFE-FONTS]` 可查[旧字体排查说明](docker.md#五切换到-docker-后仍在用旧字体)。
- **引用缺失**时，检查 `.bib` 路径、文献键及渲染日志。
- **Docker 字体下载失败**时，按[来源清单](../.docker/fonts/sources.json)核对网络。隶书优先直连 GitHub，传输中断时与 GHFast 交替重试，最多四次、共用四分钟。其他字体从原地址最多尝试三次。校验或写入失败会停止下载，遇到 `Cannot write` 请检查可用空间和权限。
