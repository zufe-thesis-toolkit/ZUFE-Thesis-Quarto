# 测试与复现

按[贡献指南](../.github/CONTRIBUTING.md#二验证改动)构建验收镜像。完整检查运行 `bash scripts/check.sh`，跳过 PDF 时加 `--contracts`。单项检查可将镜像名后的命令换成下表任一条。

| 检查内容 | 命令 |
| --- | --- |
| 元数据与特殊内容块 | `quarto pandoc lua tests/test-metadata.lua` |
| Word 目录、脚注与编号 | `python3 tests/test-docx.py -v` |
| PDF 文字、边距与引用 | `python3 tests/test-pdf-writing.py -v` |
| 评阅表与匿名稿 | `python3 tests/test-review-forms.py -v` |
| 预览刷新与错误恢复 | `python3 tests/test-preview.py` |
| 五类长文的 PDF 和 Word | `python3 tests/test-writing-stress.py --seed 20261212` |

检查失败时，在最新的 `.work/checks/run.*/artifacts/steps.tsv` 找到退出码非零的步骤，查看同目录下的 `logs/`。复现长文问题要用原命令的起始种子重跑整组。

自动检查后仍需打开 PDF 和桌面 Word，核对分页、题注、复杂公式和表格。复现样例请先去除个人信息。
