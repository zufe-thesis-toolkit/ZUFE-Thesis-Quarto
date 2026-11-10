# 开发与验收

在 [Docker 开发容器](docs/docker.md)的项目根目录执行：

```sh
bash scripts/check.sh --contracts  # 契约检查
bash scripts/check.sh              # DOCX 契约、完整 PDF 与扩展生命周期验收
python3 scripts/verify.py --package-only --work-dir .work/release
```

打包目标目录须尚不存在；报告在 `.work/checks/run.*/artifacts/`，PDF 需目视检查。依赖变更同步 `scripts/verify.py.lock`，发布新基础镜像并更新 `.docker/Dockerfile.local` 中的摘要。字体获取变更检查首次构建和[断网渲染](docs/docker.md#三离线渲染)。

DOCX 的结构及 OOXML 回归可单独运行 `python3 tests/test-docx.py`；安装包测试还会验证 `quarto use template` 和 `quarto add` 后的 Word 导出。修改 Word 样式时运行 `python3 scripts/build-docx-reference.py`，同时提交生成的 `reference.docx`；构建脚本只使用 Python 标准库和 Quarto，用户渲染不需要运行它。

DOCX 必须按 [PDF 结构与 Word 对应表](docs/docx-layout.md)进行视觉验收。在 Word 中更新完整目录，再检查所有页面，尤其是公式上下限、插图尺寸、表格位置和字体替代；仅 XML 通过或 LibreOffice 预览通过不能替代 Word 验收。现阶段本科样例与其他学位的验收范围分别记录，不把结构测试写成最终提交格式认证。

Release ZIP 仅包含写作模板、扩展和用户所需的 Docker 配置；`quarto use template` 会再排除 Docker 配置。CI 会从解压后的 ZIP 实际构建：PR 在 AMD64 运行契约检查；手动运行可选择基础镜像入口，默认在 ARM64 执行完整 PDF 验收，也可关闭 `full` 仅检查构建与契约。

提交时说明验证范围，**不要将指定字体及其缓存放入 Git 或源码包，不要发布含指定字体的镜像及构建缓存**。验证 CI 仅在临时 runner 构建含指定字体的本地镜像。

公共基础镜像使用 `.docker/Dockerfile`。推送 `docker-base-*` 标签会触发发布工作流：分别检查 AMD64、ARM64 不含指定字体，再上传 GHCR 并生成多架构摘要。将该摘要填入 `.docker/Dockerfile.local`，先验证渲染再提交；普通论文修改不需要发布基础镜像。
