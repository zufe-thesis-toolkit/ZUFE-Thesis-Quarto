# 字体自动准备与排版复现

默认使用原模板的中易宋体、黑体、楷体、仿宋、隶书和 Times New Roman 四个字形。运行时自动下载，无需在宿主机安装或提供字体；字体不随源码、镜像或发行包分发。

## 首次使用

```sh
docker compose -f .docker/compose.yaml run --build --rm --user "$(id -u):$(id -g)" render
```

Compose 构建两层镜像，准备并核验字体后，在断网容器中渲染论文。首次字体下载合计 **60,061,768 字节，约 60.1 MB**，无需 Windows ISO、FOD 或手动寻找 URL。完整缓存会复用；后续渲染去掉 `--build`。已有镜像、只需准备字体时：

```sh
docker compose -f .docker/compose.yaml run --rm tex zufe-fonts bootstrap
```

## 字体与来源

| 模板角色 | 内部字形名称 | 固定来源 |
| --- | --- | --- |
| 宋体、中文正文 | SimSun | 微软 Office 云字体服务，5.23 |
| 黑体、章节标题 | SimHei | 微软 Windows 字体服务 |
| 楷体、中文摘要与部分封面字段 | KaiTi | 微软 Windows 字体服务 |
| 仿宋、中文等宽字体 | FangSong | 微软 Windows 字体服务 |
| 隶书、硕博封面学位论文类别 | LiSu | 既有 `wuhongyi/fonts` 仓库 |
| 西文常规 | TimesNewRomanPSMT | 历史 corefonts `times32.exe` |
| 西文粗体 | TimesNewRomanPS-BoldMT | 同上 |
| 西文斜体 | TimesNewRomanPS-ItalicMT | 同上 |
| 西文粗斜体 | TimesNewRomanPS-BoldItalicMT | 同上 |
| 西文无衬线、代码与小型大写等 | Latin Modern 的 23 个字形 | 镜像内 TeX Live |

[来源清单](../.docker/fonts/sources.json)固定下载 URL、字节数及 SHA-256，[准备工具](../.docker/fonts/setup.py)核验文件和内部字形。LiSu 来自非微软官方的[既有仓库指定提交](https://github.com/wuhongyi/fonts/blob/e8383f638f73a30263ad48511b13f10fb468bdc1/simli.ttf)。Times 的历史版本与当前 Office 同名字体可能存在度量差异，比较排版应使用同一份缓存。

缓存不修改字体内容，按内部 PostScript 名称识别字形，TTC 同时记录字形序号。中文沿用模板的合成粗体／斜体，西文使用四个真实字形，数学字体保持模板配置。官方可下载来源不等于独立 Linux 使用授权，具体事实见[字体许可说明](font-licensing-review.md)。

## 缓存与核验

默认命名卷为 `zufe-fonts`，容器内路径为 `/fonts`。镜像更新、重建或重新克隆工程不会删除缓存，也不会自动替换已有完整字体文件。查看状态或重新核验：

```sh
docker compose -f .docker/compose.yaml run --rm tex zufe-fonts status
docker compose -f .docker/compose.yaml run --rm tex zufe-fonts verify
```

`manifest.json` 记录文件 SHA-256、内部字形名、TTC 序号与来源。核验重新计算哈希，并拒绝未登记字体和符号链接；九个字形齐全后才开始渲染。下载中断可重新执行 `bootstrap` 续传。`ZUFE_FONT_VOLUME` 可指定另一数据卷，不需要提供本地字体目录。

新来源的宋体 5.23 与此前 5.21 的 28,806 个共有字符轮廓、水平与垂直度量一致，另有 43 个新增字符；黑体、楷体、仿宋的渲染相关表和 Unicode 映射与此前文件相同。这些文件不能全部记为逐字节相同。固定已有排版时，保留同一份缓存和清单哈希：

```sh
ZUFE_FONT_MANIFEST_SHA256='<基准 manifest.json 的 SHA-256>' \
  docker compose -f .docker/compose.yaml run --rm --user "$(id -u):$(id -g)" render
```

## 检查实际排版

扩展的 `fonts.lock.json` 将字形绑定到正文、标题等角色，缓存清单固定实际文件。渲染会在 `.quarto/zufe-fonts/run-*/` 生成字体副本、`fonts.tex` 和 `fonts.used.json`，`.quarto/fonts.used.json` 指向最近一次准备结果。这些生成文件含私有字体，不应提交或公开发布。

渲染后检查 PDF：

```sh
docker compose -f .docker/compose.yaml run --rm --no-deps --user "$(id -u):$(id -g)" render \
  python3 _extensions/zufe-thesis/font_lock.py audit --pdf _output/index.pdf
```

审计区分清单字体、数学字体和额外字体，未嵌入字体会导致失败。外部图片或 PDF 带入的字体需人工确认，姓名、生僻字、封面与跨页内容仍应目视检查。上游角色补丁与验证范围见 [Docker 环境](docker.md#编译上游-latex-模板)。
