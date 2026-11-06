# 字体来源与核验

原版字体在首次运行时自动下载到 `zufe-fonts` 私有卷，容器内路径为 `/fonts`，不要求宿主机安装字体。首次下载约 **60.1 MB**；URL、大小、版本和 SHA-256 固定在[来源清单](../.docker/fonts/sources.json)中。

| 模板用途 | 字体 | 来源 |
| --- | --- | --- |
| 中文正文 | SimSun | 微软 Office 云字体服务，5.23 |
| 中文标题 | SimHei | 微软 Windows 字体服务 |
| 中文摘要及部分封面字段 | KaiTi | 微软 Windows 字体服务 |
| 中文等宽内容 | FangSong | 微软 Windows 字体服务 |
| 硕博封面学位论文类别 | LiSu | 既有 `wuhongyi/fonts` 固定提交 |
| 西文正文 | Times New Roman 常规、粗体、斜体、粗斜体 | 历史 corefonts `times32.exe` |
| 西文无衬线、代码与小型大写等 | Latin Modern 的 23 个字形 | 镜像内 TeX Live |

Docker 固定工具环境；[扩展内置映射](../_extensions/zufe-thesis/fonts.py)负责将字体绑定到正文、标题等角色。中文沿用模板的合成粗体／斜体，西文正文使用四个真实字形。字体内部名称相同也可能存在版本差异，复现排版须保留同一套实际文件。

## 缓存与核验

完整缓存会复用，不随镜像重建自动替换。`manifest.json` 记录文件哈希、内部字形、TTC 序号与来源；核验拒绝损坏文件、未登记字体和符号链接。渲染前自动核验，编译阶段关闭网络；也可单独检查：

```sh
docker compose -f .docker/compose.yaml run --rm tex zufe-fonts verify
docker compose -f .docker/compose.yaml run --rm --no-deps --user "$(id -u):$(id -g)" render \
  python3 _extensions/zufe-thesis/fonts.py audit --pdf _output/index.pdf
```

下载中断可用 `tex zufe-fonts bootstrap` 续传。`ZUFE_FONT_VOLUME` 可更换卷名；设置 `ZUFE_FONT_MANIFEST_SHA256` 可要求清单与已有基线一致。默认从 `/fonts` 读取指定字体，并通过容器的 Fontconfig 与 TeX Live 查找其余字体；`font-dir` 可指定容器内的其他目录。

`.quarto/fonts.used.json` 记录实际使用结果，`.quarto/zufe-fonts/` 保存每次渲染的字体副本。它们不应公开发布。PDF 审计检查字体嵌入与身份，姓名、生僻字、封面和跨页内容仍需目视检查。

## 使用许可

九个指定字形的字体文件不随本项目源码、镜像或发行包分发，只保存在私有卷和渲染缓存中。官方可下载不等于独立 Linux 使用许可，指定中文字体的授权未核实。参见[微软字体 FAQ](https://learn.microsoft.com/en-us/typography/fonts/font-faq)及 [Office 云字体说明](https://support.microsoft.com/en-us/office/fonts/cloud-fonts-in-office)。

LiSu 来自非微软官方的[既有仓库指定文件](https://github.com/wuhongyi/fonts/blob/e8383f638f73a30263ad48511b13f10fb468bdc1/simli.ttf)。Times 历史包的[原包 EULA](../.docker/fonts/licenses/corefonts.txt)允许无限安装与使用，但仍要求遵守不改名、不修改及完整附许可再分发等条件；它不覆盖现代 Office 版本或五个中文字体。[提取记录](../.docker/fonts/README.md#license-notice)保留原包与许可文本的核验信息。
