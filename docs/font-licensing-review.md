# 字体来源与使用许可说明

核查日期：2026-11-07。

本项目采用 Linux 双镜像、首次自动获取字体、私有数据卷和离线渲染，保留 SimSun、SimHei、KaiTi、FangSong、LiSu 与 Times New Roman 四个字形。技术流程无需购买或准备 Windows／Office，也不依赖宿主机字体。

字体文件不随本项目源码、镜像或发行包分发，只保存在本机私有卷及渲染缓存中。这降低了本项目直接再分发字体的暴露，但尚未取得指定中文字体的独立 Linux 使用许可。现有证据不能量化诉讼风险，也不能排除严重法律后果；本项目不作“低风险”或使用已获授权的保证。

## 来源与已知许可事实

| 字体 | 固定来源 | 已知事实 |
| --- | --- | --- |
| SimSun | 微软 `fs.microsoft.com` Office 云字体服务 | 官方说明面向 Office 应用；字体内许可援引所附微软产品或服务条款，公开下载不额外授予独立 Linux 使用权 |
| SimHei、KaiTi、FangSong | 微软 `fs.microsoft.com` Windows 字体服务 | 来源与文件哈希已固定，尚未取得独立 Linux 使用的专门许可 |
| LiSu | 既有 `wuhongyi/fonts` 固定提交 | 非微软官方来源，使用与再分发许可尚未核实 |
| Times New Roman 四个字形 | 历史 `times32.exe` corefonts 包 | 原包 EULA 允许无限安装和使用，未限定 Windows；仍须遵守不改名、不修改以及完整附许可再分发等条件。此许可不覆盖现代 Office 版本或其他中文字体 |

具体 URL、版本、字节数和 SHA-256 见[固定来源清单](../.docker/fonts/sources.json)。LiSu 使用[既有仓库的指定文件](https://github.com/wuhongyi/fonts/blob/e8383f638f73a30263ad48511b13f10fb468bdc1/simli.ttf)。Times 历史包的[原包 EULA](../.docker/fonts/licenses/corefonts.txt)与[提取核验记录](../.docker/fonts/licenses/README.md)保存在仓库中。

## 下载、使用与 PDF 嵌入

自动下载和哈希核验确认文件身份，私有缓存控制本项目的分发方式；这些措施不改变许可，也不把 `license_status: not-verified` 变成授权证明。字体卷及 `.quarto/` 中的字体副本不应公开上传。

微软区分字体软件的复制、再分发与文档嵌入。符合字体嵌入限制的 PDF 有单独规则，但生成 PDF 或仅嵌入子集本身不能补足字体使用许可。参见[微软字体 FAQ](https://learn.microsoft.com/en-us/typography/fonts/font-faq)与 [Office 云字体说明](https://support.microsoft.com/en-us/office/fonts/cloud-fonts-in-office)。来源锁定、私有缓存和 PDF 对照均不能作为法律风险大小的证明。
