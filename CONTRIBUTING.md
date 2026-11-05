# 开发指南

## 一、本地检查

维护扩展时，在本仓库根目录运行与 CI 相同的完整检查：

```bash
bash scripts/check.sh
```

验收环境为 macOS、Quarto 1.10.18、uv 0.12.5、BasicTeX 和 Homebrew Biber；Python 3.12.13 由 uv 按需准备。基础软件安装见 [README 快速开始](README.md#一快速开始)。

字体须按[字体设置](docs/font.md)准备于扩展资源目录 `_extensions/zufe-thesis/zufe-quarto-assets/fonts/` 或系统中；可用 `ZUFE_FONT_DIR` 指定独立目录。字体不进入测试安装包。

每次检查会新建临时空白用户宏包目录，运行依赖安装、模拟测试、匿名检查、全部 PDF 回归及扩展安装、更新和移除验证；不修改原有 TeX 宏包目录。

PDF、日志和耗时保存在 `.work/checks/run.*/artifacts/`，临时环境在结束后清理。检查通过后，还应查看代表性 PDF 的页面、编号和匿名结果。

## 二、提交与 CI

在开发分支上修改，先完成本地检查并提交，再将准备审查的改动推送到 GitHub、创建 PR。PR 说明写清改动目的和验证结果。

- 未创建正式 PR 的分支 push 和草稿 PR 不运行完整 CI。
- 创建、重新打开或更新正式 PR，以及将草稿转为 Ready 时，运行完整 CI；也支持手动触发。
- 合并后的 `main` 更新不重复运行 CI。合并前确认最新提交的检查通过，并检查 PDF 产物。

## 三、上游版本检查

扩展内的 [`upstream.json`](_extensions/zufe-thesis/upstream.json) 记录已适配的上游正式版本、对应提交和保留的差异。更新它之前，先对照源码并完成 PDF 回归，不能只修改版本号。

```bash
python3 scripts/check-upstream.py
```

`Check upstream release` 每周一北京时间 09:17（GitHub 调度可能延迟）检查一次，也可在 Actions 手动运行。它只查询最新正式 Release，不安装 TeX、不渲染、不自动更新。发现不同版本时检查失败并在运行摘要提示；返回码 `0` 表示版本一致，`1` 表示需要评估新版本，`2` 表示配置或网络检查失败。此检查独立于 PR 的 PDF 验收。
