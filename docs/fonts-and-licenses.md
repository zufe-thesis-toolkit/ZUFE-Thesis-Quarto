# 字体、许可与来源

## 项目与上游

本项目新增的 Quarto 适配代码与文档使用仓库根目录的 [AGPL-3.0](../LICENSE)。引入的 LaTeX 模板来自 [sqsssq/ZUFE-Thesis v1.2.1](https://github.com/sqsssq/ZUFE-Thesis/tree/v1.2.1)，对应提交 `c77b62afe0884eb77bde6b1c85f14f60aa5d3f85`，保留其 MIT 许可与 `Copyright (c) 2022 Qing Shi` 署名。

扩展安装后仍携带 [上游来源记录](../_extensions/zufe-thesis/UPSTREAM.md) 和 [上游 MIT 许可](../_extensions/zufe-thesis/LICENSE.upstream)，不会因 starter 不复制根目录文档而丢失这些说明。

字体、学校图形等第三方素材保留各自权利归属，不因随仓库或扩展分发而改用 AGPL。项目维护者已确认本次字体随扩展提供的非商业授权范围；该范围不扩大为通用商业字体授权。

## 捆绑字体

字体文件直接取自该上游版本的 `fonts/`，无需安装到操作系统字体目录。下表的名称与版权方来自字体内嵌 `name` 表。

| 文件 | 字体名称 | 文件内声明的权利人 |
| --- | --- | --- |
| `simhei.ttf` | SimHei / 黑体 | Beijing ZhongYi Electronics Co.，1995–2005；北京中易中标电子信息技术有限公司 |
| `stkaiti.ttf` | STKaiti / 华文楷体 | Changzhou SinoType Technology Co., Ltd.，1991–1998；常州华文印刷新技术有限公司 |
| `stsong.ttf` | STSong / 华文宋体 | Changzhou SinoType Technology Co., Ltd.，1991–1998；常州华文印刷新技术有限公司 |

这三份文件的字体名称表包含版权声明，但没有内嵌单独的许可说明或许可链接。仓库中的模板软件许可证不代替字体授权条件。

## 系统字体与回退

扩展保留上游的字体探测顺序：

- 西文正文优先使用系统的 Times New Roman，不存在时使用 TeX Gyre Termes。
- 隶书依次探测 `LiSu`、`隶书`、`STLiti`、`华文隶书`、`Baoli SC`；均不可用时回退为捆绑黑体。
- `\xihei`、`\mystsong`、`\mystkaiti` 使用捆绑文件；`\lishu` 使用上述系统探测结果或黑体回退。

因此，macOS、Windows、Linux 可使用不同的西文或隶书字体。跨平台渲染测试验证编译及结构；某个平台的行宽、换行和分页仍可能与另一个平台不同。比较两份 PDF 时，应同时记录 Quarto、TeX Live 和实际字体环境。

## 模板来源元数据

上游默认在 PDF 的 Creator、Producer、Subject、Keywords 等字段写入模板来源信息。这些信息不是可见水印。设置 `zufe-thesis.provenance: false` 可关闭上游来源标记；匿名模式会同时关闭该标记并清理 PDF 作者信息。

这里的 provenance 仅指模板生成来源，不是个人信息保护开关。单独关闭它不会匿名化论文。
