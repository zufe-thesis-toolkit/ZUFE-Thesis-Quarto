# 上游来源与适配边界

- 项目：https://github.com/sqsssq/ZUFE-Thesis
- 版本：v1.2.1
- 提交：c77b62afe0884eb77bde6b1c85f14f60aa5d3f85
- 上游代码许可：MIT，完整声明见 `LICENSE.upstream`。
- 本扩展适配代码：AGPL-3.0，见 `LICENSE`。

`zufe-quarto.cls` 来自上游 `zufe.cls`，仅重命名 class，并将资源路径加上
`zufe-quarto-assets/` 前缀。页面、图片和字体保存在该资源目录，保留上游内容。
Quarto 的参数、页序以及加强匿名行为集中在 `template.tex` 和 `zufe.lua`。

三份字体 `simhei.ttf`、`stsong.ttf`、`stkaiti.ttf` 来自上述上游版本。
本项目维护者已确认其非商业使用及随模板分发安排；字体属于第三方资源，
不因置于本仓库而适用适配代码的 AGPL 许可，也不在此另行授予商业用途权利。
学校标识和字体均保留原权利归属。

博士资源沿用上游硕士占位版式，不代表已验证博士论文规范。
匿名行为的上游范围讨论：https://github.com/sqsssq/ZUFE-Thesis/issues/6
