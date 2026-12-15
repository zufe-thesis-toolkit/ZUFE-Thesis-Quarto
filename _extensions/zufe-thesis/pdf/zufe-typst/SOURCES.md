# 版式来源

本目录内置 [ZUFE-Thesis-Typst v2.0.7](https://github.com/zufe-thesis-toolkit/ZUFE-Thesis-Typst/tree/b9c2fba95dc958403607a7e728b31dfdb46f351b/.zufe) 的版式，采用 [Apache-2.0](LICENSE)。预览和导出都读取本地文件，更新上游模板不会改变已有论文。字体需另行准备。

上游发布包 `zufe-thesis-typst.zip` 的 SHA-256 为 `9ac0451cf7ecdd501b422e065d9190a6bc1aa6a51f9ddf8eda066a3514d309fb`。

Quarto 沿用上游的 `lib.typ` 和 `src/`，调整校徽路径、PDF 来源信息和公式分行提示。临时预览省略 PDF 属性中的标题和作者，正式导出不受影响。

固定页面和[校徽](../zufe-quarto-assets/InitFile/)源于 [ZUFE-Thesis](https://github.com/sqsssq/ZUFE-Thesis)，保留 [MIT 许可](../LICENSE)。另见[评阅表来源](assets/review/sources.json)和 [GB/T 7714 样式](src/styles/gb7714-2015-numeric.csl)中的作者署名及 CC BY-SA 3.0 声明。
