# 开发与验收

## 一、项目结构

扩展入口为 `_extensions/zufe-thesis/_extension.yml`：`shared/` 放共用规则，`pdf/` 放 LaTeX 模板与资源，`docx/` 放 Word 转换器与样式。用户指南放在 `docs/`，检查脚本与样例放在 `scripts/`、`tests/`。

## 二、验证改动

### 2.1 自动检查

在 [Docker 开发容器](../docs/docker.md)的项目根目录运行：

```sh
bash scripts/check.sh --contracts  # 不编译 PDF 的快速检查
bash scripts/check.sh              # 完整验收
python3 tests/test-docx.py          # 单独检查 Word 导出
```

报告位于 `.work/checks/run.*/artifacts/`。提交时注明验证范围；CI 配置见 [verify.yml](workflows/verify.yml)。

### 2.2 排版与样式

修改 Word 样式后运行 `python3 scripts/build-docx-reference.py`，并提交生成的 `_extensions/zufe-thesis/docx/reference.docx`。

用 Word 打开样稿，等待分页后更新整个目录，再对照 PDF 检查字体、间距、公式和图表分页。边界样例为 `tests/fixtures/docx-math.qmd`、`docx-pagination.qmd`；后者的 `figure.png` 取自扩展的 `pdf/zufe-quarto-assets/InitFile/bachelor/schoolLogo.png`。XML 检查不能替代目视验收，学位与平台需分别记录。

### 2.3 架构与环境变更

涉及目录、渲染链、依赖或 Docker 的大型改动，先提交留档，再完成以下复测：

1. 停止本项目的 Compose／Dev Container。使用临时 builder 和新镜像名，通过 `docker buildx build --pull --no-cache --load` 重建 `.docker/Dockerfile.local`，从固定摘要重新拉取基础镜像，不复用旧构建缓存。
2. 用新镜像断网运行完整 `bash scripts/check.sh`。从新 ZIP 解压后执行 `.docker/build.cmd`，再验证 `quarto use template`、`quarto add` 及 Compose 的 PDF／DOCX 导出。
3. 对照改动前后的 PDF／Word 排版，检查字体、分页、目录和对象间距；目录变更还需核对文档链接、CI 路径、ZIP 内容及排除规则。记录所测平台和差异。
4. 完成后删除本次临时容器、镜像和 builder，保留报告。清理仅限本项目，不需要清空全机 Docker 数据。

发布前手动运行 CI 的完整模式（`full: true`）；普通 PR 检查不覆盖完整 PDF 验收。

## 三、打包与环境维护

### 3.1 发行包

```sh
python3 scripts/verify.py --package-only --work-dir .work/release
```

目标目录须尚不存在；输出 `zufe-thesis.zip`。仅打包不代表验收通过，发布前须验证该 ZIP 的安装与渲染。

每次 Release 附带以下文件，均来自待发布的同一提交；文件名中的 `<版本>` 如 `v1.1.0`：

| 附件 | 内容与要求 |
| --- | --- |
| `zufe-thesis.zip` | 通过安装与渲染验收的写作模板和扩展 |
| `zufe-thesis-example-<版本>.pdf` | 从该 ZIP 安装后渲染并目视检查的示例 PDF |
| `zufe-thesis-example-<版本>.docx` | 同一示例的 Word，完成分页、目录更新与目视检查 |
| `validation-<版本>.zip` | 从 `.work/checks/run.*/artifacts/` 整理完整验收摘要、环境版本及必要日志，补充 PDF／Word 目视结果和未测范围 |
| `SHA256SUMS.txt` | 上述四个最终附件的 SHA-256 校验值，不包含自身 |

附件定稿后再生成校验清单；上传后下载复核。GitHub 自动生成的源码压缩包不能替代 `zufe-thesis.zip`。验收 CI 上传检查报告，Release 附件由维护者整理上传。

**私有字体及其缓存不得提交或打包；含字体的本地镜像和构建缓存不得发布。**

### 3.2 Docker 依赖

依赖变化时同步 `scripts/verify.py.lock`，发布新基础镜像并更新 `.docker/Dockerfile.local` 的摘要。`docker-base-*` 标签触发基础镜像发布；字体获取变化还需检查首次构建与[离线渲染](../docs/docker.md#三离线渲染)。普通论文和文档修改无需重建基础镜像。

仅调整宿主机启动脚本中的本地镜像标签时，同步两个平台的脚本、相关测试预期与使用文档即可，无需重发公共基础镜像或修改固定摘要。

仓库迁入 `zufe-thesis-toolkit` 后，基础镜像发布工作流将新镜像推送到 `ghcr.io/zufe-thesis-toolkit/zufe-quarto-base`。当前固定摘要仍引用个人账号下的公共镜像；保留该镜像，供现有版本及已下载的安装包使用。首次发布组织镜像后，先在 GitHub Packages 中将其设为公开，确认两个架构均可匿名拉取，再更新 `.docker/Dockerfile.local` 的命名空间与摘要。
