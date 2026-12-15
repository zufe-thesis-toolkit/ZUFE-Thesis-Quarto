# 本机安装

使用 [Docker](docker.md) 可跳过本机安装。桌面 Word 仍需[安装字体](docx.md#二环境要求)。

## 一、本机工具

安装 [Quarto 1.10.18+](https://quarto.org/docs/get-started/) 和[下表字体](#二字体与许可)。PDF 使用 [Quarto 内置的 Typst](https://quarto.org/docs/output-formats/typst.html)。

**新建论文**　在空目录运行以下命令，进入含 `index.qmd` 的文件夹。

```sh
quarto use template https://github.com/zufe-thesis-toolkit/ZUFE-Thesis-Quarto/releases/latest/download/zufe-thesis.zip
```

**已有项目**　在项目根目录安装扩展，设置 `format: zufe-thesis-pdf`。

```sh
quarto add https://github.com/zufe-thesis-toolkit/ZUFE-Thesis-Quarto/releases/latest/download/zufe-thesis.zip
```

**导出 PDF**　在项目根目录运行 `quarto render index.qmd --to zufe-thesis-pdf`。模板输出到 `_output/index.pdf`。

## 二、字体与许可

| 用途 | 字体 | Docker 来源 |
| --- | --- | --- |
| 中文正文 | SimSun | 微软 Office 云字体 5.23 |
| 标题、摘要、封面与代码 | SimHei、KaiTi、FangSong | 微软 Windows 字体服务 |
| 硕博封面类别 | LiSu | [wuhongyi/fonts 固定版本](https://github.com/wuhongyi/fonts/blob/e8383f638f73a30263ad48511b13f10fb468bdc1/simli.ttf)，非微软官方来源 |
| 西文正文 | Times New Roman 常规、粗体、斜体、粗斜体 | 历史 corefonts `times32.exe` |
| 公式、无衬线、代码 | [Latin Modern Math](https://ctan.org/pkg/lm-math)、[Latin Modern Sans、Mono 9 和 Mono 12](https://ctan.org/pkg/lm) | Debian `fonts-lmodern` |

> [!CAUTION]
> 中文字体和 Times New Roman 不随模板分发。Docker 自动安装仅供个人学习，请确认[字体来源](../.docker/fonts/sources.json)与[许可](../.docker/fonts/README.md#license-notice)。请勿分享含字体的本地镜像、归档和构建缓存。

将获授权的字体安装到系统，或放入 `_extensions/zufe-thesis/pdf/zufe-quarto-assets/fonts/`。项目字体优先，更新扩展前请备份。

```text
simsun.ttf（也支持 simsun.ttc）  simhei.ttf  simkai.ttf  simfang.ttf  simli.ttf
times.ttf  timesbd.ttf  timesi.ttf  timesbi.ttf
latinmodern-math.otf  lmsans10-regular.otf  lmmono9-regular.otf  lmmono12-regular.otf
```

缺字或分页异常时，在项目根目录检查可用字体。若扩展路径含作者目录，请相应调整。

```sh
quarto typst fonts --font-path _extensions/zufe-thesis/pdf/zufe-quarto-assets/fonts
```
