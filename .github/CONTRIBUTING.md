# 开发与验收

## 项目结构

扩展入口为 `_extensions/zufe-thesis/_extension.yml`：`shared/` 放共用规则，`pdf/` 放 LaTeX 模板与资源，`docx/` 放 Word 转换器与样式。用户指南放在 `docs/`，检查脚本与样例放在 `scripts/`、`tests/`。

## 验证改动

### 自动检查

在 [Docker 开发容器](../docs/docker.md)的项目根目录运行：

```sh
bash scripts/check.sh --contracts  # 不编译 PDF 的快速检查
bash scripts/check.sh              # 完整验收
python3 tests/test-docx.py          # 单独检查 Word 导出
```

报告位于 `.work/checks/run.*/artifacts/`。提交时注明验证范围；CI 配置见 [verify.yml](workflows/verify.yml)。

### 排版与样式

修改 Word 样式后运行 `python3 scripts/build-docx-reference.py`，并提交生成的 `_extensions/zufe-thesis/docx/reference.docx`。

用 Word 打开样稿，等待分页后更新整个目录，再对照 PDF 检查字体、间距、公式和图表分页。边界样例为 `tests/fixtures/docx-math.qmd`、`docx-pagination.qmd`；后者的 `figure.png` 取自扩展的 `pdf/zufe-quarto-assets/InitFile/bachelor/schoolLogo.png`。XML 检查不能替代目视验收，学位与平台需分别记录。

## 打包与环境维护

### 发行包

```sh
python3 scripts/verify.py --package-only --work-dir .work/release
```

目标目录须尚不存在；输出 `zufe-thesis.zip`。仅打包不代表验收通过，发布前须验证该 ZIP 的安装与渲染。

**私有字体及其缓存不得提交或打包；含字体的本地镜像和构建缓存不得发布。**

### Docker 依赖

依赖变化时同步 `scripts/verify.py.lock`，发布新基础镜像并更新 `.docker/Dockerfile.local` 的摘要。`docker-base-*` 标签触发基础镜像发布；字体获取变化还需检查首次构建与[离线渲染](../docs/docker.md#三离线渲染)。普通论文和文档修改无需重建基础镜像。
