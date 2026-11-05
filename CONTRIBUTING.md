# 开发指南

## 一、本地检查

提交排版或加载逻辑的改动前，在已准备好字体的 macOS 上运行完整验收：

```bash
bash scripts/check.sh
```

验收环境为 macOS、Quarto 1.10.18、uv 0.12.5、BasicTeX 和 Homebrew Biber；Python 3.12.13 由 uv 按需准备。基础软件安装见 [README 快速开始](README.md#一快速开始)。

字体须按[字体设置](docs/font.md)准备于扩展资源目录 `_extensions/zufe-thesis/zufe-quarto-assets/fonts/` 或系统中；可用 `ZUFE_FONT_DIR` 指定独立目录。字体不进入测试安装包。

每次检查会新建临时空白用户宏包目录，运行依赖安装、模拟测试、匿名检查、全部 PDF 回归及扩展安装、更新和移除验证；不修改原有 TeX 宏包目录。

PDF、日志和耗时保存在 `.work/checks/run.*/artifacts/`，临时环境在结束后清理。检查通过后，还应查看代表性 PDF 的页面、编号和匿名结果。

## 二、提交与 CI

GitHub 托管检查不接收私有字体，仅运行安装打包、字体加载及故障处理测试。可在本地执行同一入口：

```bash
bash scripts/check.sh --contracts
```

这项检查不安装 TeX、不渲染 PDF，不能代替上方完整验收。完整验收会检查实际 PDF 的字体角色、页序、编号、匿名内容及安装生命周期。在开发分支上修改，先完成本地验收并提交，再创建 PR；PR 说明列出实际运行结果和代表 PDF。

- 未创建正式 PR 的分支 push 和草稿 PR 不运行托管检查。
- 创建、重新打开或更新正式 PR，以及将草稿转为 Ready 时，运行托管检查；也支持手动触发。
- 合并后的 `main` 更新不重复运行 CI。合并前确认最新提交的托管检查通过，并确认同一份改动已完成本机完整 PDF 验收。
