# 环境与常见问题

## 安装 Quarto 后，为什么还需要 TeX？

Quarto 负责解析 QMD、计算与文档转换。本格式使用原模板的 LaTeX 排版，生成 PDF 还需要 XeLaTeX、Biber 和宏包。推荐首次执行：

```sh
quarto install tinytex
quarto check
```

已经使用 TeX Live 或 MacTeX 时可以复用，无需安装第二套。Quarto 的自动宏包安装依赖 `tlmgr`，本项目的目标路径是 TinyTeX/TeX Live；其他 TeX 发行版没有同等测试承诺。[Quarto PDF 引擎说明](https://quarto.org/docs/output-formats/pdf-engine.html)

## 扩展会自动安装 TinyTeX 吗？

不会。`quarto add` / `quarto use template` 安装格式与写作文件；`quarto install tinytex` 是单独的环境准备步骤。已具备 TinyTeX 或 TeX Live 时，Quarto 可在渲染中自动补齐缺少的宏包。首次运行需要网络，后续通常复用已安装的包。

## 怎么确认使用了正确版本？

```sh
quarto --version
quarto check
quarto inspect index.qmd
```

本扩展最低要求 Quarto 1.10.18。检查解析结果中的格式是否为 `zufe-thesis-pdf`，然后实际运行完整渲染：

```sh
quarto render index.qmd --to zufe-thesis-pdf
```

`inspect` 成功不等于 PDF 已生成。若要复现某次发布，使用该发布的固定 tag，并记录本机 TeX Live 与字体环境。

## 找不到 XeLaTeX、Biber 或宏包

先运行 `quarto check`，区分未安装 TeX、引擎不可用与缺少具体宏包。重新运行渲染并看第一个有效错误；不要仅因最后一行写着“编译失败”就重新安装整个环境。

TinyTeX/TeX Live 的年度版本落后于当前远端宏包仓库时，自动安装可能失败；按 Quarto 官方说明更新相应 TeX 环境。已有其他 TeX 安装、希望明确不用 Quarto 管理的 TinyTeX 时，可在格式配置中使用 `latex-tinytex: false`。

## 中文缺字，或两台电脑分页不同

先检查字体资源是否随扩展完整安装，以及日志是否出现 missing character/font 错误。Times New Roman 和隶书仍沿用上游系统探测；不同系统的回退字体会改变行宽与分页。具体列表见 [字体说明](fonts-and-licenses.md)。

原模板的 `\mystsong`、`\mystkaiti` 等命令仍可在 raw LaTeX 中使用。新增生僻字后应检查 PDF 中的实际字形，不能只看编译退出码。

## 参考文献为空或显示问号

确认 `bibliography` 指向存在的 `.bib`，正文使用了准确的文献键，例如 `[@example2026]`。扩展使用 BibLaTeX/Biber；完整的 `quarto render` 会处理多轮编译。查看日志中的 Biber 错误、重复键或无效数据，修正后重新渲染。

不要另行加载 natbib、重复配置 BibLaTeX 或再手写一份参考文献页。

## 硕士设置 report-style 后为什么没有变成实践报告？

这是上游规则：`report-style` 只影响本科。硕士和博士忽略有效的 `0/1/2` 值；实践报告应使用 `degree: bachelor`。

## 中文日期为什么提示 Invalid Date？

Quarto 会在调用扩展前解析标准 `date`。使用 `date: "2026-06-01"` 和 `date-format: "YYYY年M月"`，或把自由文本放在 `zufe-thesis.date-cn: "2026年6月"`。后者也适用于“二〇二六年六月”等写法。英文扉页使用独立的 `date-en`。

## 为什么匿名稿没有声明、扉页、致谢和封底？

这些页面可能包含作者、导师、学校等身份信息。本扩展的匿名规则会省略它们，并清空封面身份字段、PDF 作者及来源元数据。正文、图片和引用里的个人线索仍由作者检查，详见 [匿名输出](options.md#匿名输出)。

## 可以输出 HTML、Word 或 Typst 吗？

QMD 内容可以另行用 Quarto 的其他格式处理，但本扩展只适配 `zufe-thesis-pdf`。不能把普通 HTML/Word 输出称为符合本论文模板的成品。

## 新建章节后怎样加入论文？

在 `article/` 创建 `.qmd`，在 `index.qmd` 中加入对应 `{{< include ... >}}`。included 文件通常不重复写 YAML，资源路径按入口文档组织。随后渲染整个 `index.qmd`，检查章节、目录和跨章引用。

## 如何升级扩展？

先在 Git 中保存论文内容。执行 `quarto add SeraphinaGlacia/ZUFE-Thesis-Quarto@新版本tag`，查看扩展变更并完整渲染。已有的 `index.qmd`、`article/` 和项目 YAML 是自己的论文文件；扩展升级不会自动替你迁移这些文件。

不要手工修改扩展里的字体或上游页面来保存论文信息，否则下次升级可能覆盖改动。新增配置优先放在项目 YAML 或自己的 `.tex` 导言区文件中。

## 本地编译与持续集成的验证范围是什么？

测试针对 macOS、Windows、Linux 上的真实 PDF 渲染，包含五种学位/报告模式及匿名版本。具体是否通过、所用版本与生成物应查看对应提交的 [GitHub Actions](https://github.com/SeraphinaGlacia/ZUFE-Thesis-Quarto/actions) 和 Release 说明。测试不能替代对本人最终论文的页面检查，也不改变博士模板仍为上游占位实现的事实。
