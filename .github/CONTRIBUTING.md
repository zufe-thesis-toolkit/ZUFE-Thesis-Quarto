# 贡献指南

请遵守[行为准则](CODE_OF_CONDUCT.md)。[反馈问题](https://github.com/zufe-thesis-toolkit/ZUFE-Thesis-Quarto/issues)时，附系统与工具版本、最小 QMD、命令、首条报错和预期结果。排版问题请注明稿件类型与页码。

> [!CAUTION]
> 用虚构信息替换姓名、学号和导师资料。请勿上传完整论文或评阅意见。

## 一、提交修改

从 `main` 新建分支。PR 说明改动原因、验证结果和未测范围。版式调整请附前后对照。

共用版式在 [ZUFE-Thesis-Typst](https://github.com/zufe-thesis-toolkit/ZUFE-Thesis-Typst) 修复。QMD 转换、预览和 Word 导出在本仓库修改。

## 二、验证改动

在完整仓库根目录运行。仅改文档时，核对链接、命令和示例即可。

```sh
docker build --target verify -f .docker/Dockerfile.local -t zufe-quarto:verify .
docker run --init --rm --network none -v "$PWD:/work" zufe-quarto:verify bash scripts/check.sh
```

- 末尾加 `--contracts` 可跳过 PDF 渲染。单项命令和失败复现见[测试说明](../tests/README.md)。
- 改版式后，逐页核对五类稿件的封面、目录、图表、公式及[评阅表原件](../tests/fixtures/review-forms/)。Word 中更新整个目录后再检查分页。
- 改 Word 样式后运行 `python3 scripts/build-docx-reference.py`，提交生成的 `reference.docx`。

## 三、维护与发布

- [版式同步](workflows/sync-typst.yml)使用两个单仓库密钥。`TYPST_READ_TOKEN` 只读 Typst 仓库内容，`TYPST_PR_TOKEN` 只读写 Quarto 仓库的拉取请求。
- 发布前运行[完整 CI](workflows/verify.yml)（`full: true`），用新解压的模板验证预览与导出。改 Docker 依赖时复测首次构建和[离线导出](../docs/docker.md#三离线渲染)。
- 从同一提交生成 `zufe-thesis.zip`、官网预览用的 `zufe-thesis-example-<tag>.pdf`、Word 样稿、五类范文及验收报告，核对 `SHA256SUMS.txt`。勿发布私有字体、含字体的本地镜像或缓存。
