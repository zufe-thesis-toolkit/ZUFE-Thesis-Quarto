# 开发与验收

扩展入口是 `_extensions/zufe-thesis/_extension.yml`：`shared/` 存放共用论文规则，`pdf/` 存放 LaTeX 模板、过滤器与资源，`docx/` 存放 Word 转换器、样式和 CSL。用户指南统一在 `docs/`，仓库说明与贡献指南在 `.github/`。

在 [Docker 开发容器](../docs/docker.md)的项目根目录执行：

```sh
bash scripts/check.sh --contracts  # 契约检查
bash scripts/check.sh              # DOCX 契约、完整 PDF 与扩展生命周期验收
python3 scripts/verify.py --package-only --work-dir .work/release
```

打包目标目录须尚不存在；报告在 `.work/checks/run.*/artifacts/`，PDF 需目视检查。依赖变更同步 `scripts/verify.py.lock`，发布新基础镜像并更新 `.docker/Dockerfile.local` 中的摘要。字体获取变更检查首次构建和[断网渲染](../docs/docker.md#三离线渲染)。

DOCX 回归可单独运行 `python3 tests/test-docx.py`；安装包测试覆盖 `quarto use template` 和 `quarto add` 后的 Word 导出。修改 Word 样式后运行 `python3 scripts/build-docx-reference.py`，同时提交生成的 `reference.docx`；此脚本只供维护者使用。

修改排版需对照 XeLaTeX PDF 与 Word 实际输出：等待 Word 分页后更新整个目录，逐页检查字体、对象间距、公式上下限及题注分页。OOXML 检查与 LibreOffice 预览不能替代 Word 验收；记录所测学位和平台，不把结构测试当作提交格式认证。

页尾边界样例在 `tests/fixtures/docx-math.qmd` 和 `docx-pagination.qmd`，其中填充段落用于触发分页。人工复测时将样例与 `_extensions/` 复制到独立工作区，分页样例另需将扩展内 `pdf/zufe-quarto-assets/InitFile/bachelor/schoolLogo.png` 复制为 `figure.png`；分别导出 PDF、DOCX 后对照。

Release ZIP 仅包含写作模板、扩展和用户所需的 Docker 配置；`quarto use template` 会再排除 Docker 配置。CI 会从解压后的 ZIP 实际构建：PR 在 AMD64 运行契约检查；手动运行可选择基础镜像入口，默认在 ARM64 执行完整 PDF 验收，也可关闭 `full` 仅检查构建与契约。

提交时说明验证范围，**不要将指定字体及其缓存放入 Git 或源码包，不要发布含指定字体的镜像及构建缓存**。验证 CI 仅在临时 runner 构建含指定字体的本地镜像。

公共基础镜像使用 `.docker/Dockerfile`。推送 `docker-base-*` 标签会触发发布工作流：分别检查 AMD64、ARM64 不含指定字体，再上传 GHCR 并生成多架构摘要。将该摘要填入 `.docker/Dockerfile.local`，先验证渲染再提交；普通论文修改不需要发布基础镜像。
