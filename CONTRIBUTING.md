# 开发指南

## 容器验收

构建两层镜像，再运行无需私有字体的契约检查：

```sh
docker compose -f .docker/compose.yaml build
docker compose -f .docker/compose.yaml run --rm --no-deps --user "$(id -u):$(id -g)" render \
  bash scripts/check.sh --contracts
```

`--no-deps` 跳过字体准备服务。检查覆盖加载器、验证器故障处理、扩展打包、源码归档与安装边界，不代表完整论文排版通过。

完整验收由字体准备服务先核验或填充缓存，再进入断网验证容器：

```sh
docker compose -f .docker/compose.yaml run --rm --user "$(id -u):$(id -g)" render \
  bash scripts/check.sh
```

完整验收使用镜像内的 Quarto、Python、XeLaTeX 和 Biber，检查字体角色、页序、编号、匿名输出、摘要、图表、代码样式及扩展安装／更新／移除。PDF、日志和环境记录在 `.work/checks/run.*/artifacts/`，结束后还需目视检查代表性 PDF。

自动准备流程须另用全新字体卷验收，证明无需宿主机字体即可取得九个字形并渲染；随后断网复用同一卷再次编译。已有字体缓存的渲染成功不能代替冷启动验收。

验证依赖来自 `scripts/verify.py.lock`，宿主机无需安装 uv 或 Python。修改依赖时同步更新锁文件，并重建 Quarto 层。`scripts/check.sh` 是容器内的统一检查入口。

## 分层边界

- `.docker/tex/` 提供可供上游复用的 TeX 环境；变更须同时验证上游 `main.tex` 和本扩展。
- `.docker/quarto/` 加入 Quarto 与验证依赖；变更须验证 `index.qmd` 与代表性格式。
- `.docker/fonts/` 维护运行时字体下载与身份核验；字体只进入私有缓存。
- `.docker/compose.yaml` 通过 `additional_contexts: service:tex` 连接两层构建，并分开联网字体准备与断网渲染。
- `_extensions/zufe-thesis/` 保留格式、模板、字体角色与上游来源记录；指定字体缺失时明确报错，不静默替换字族。

镜像不携带论文内容或私有字体。字体、下载文件及包含字体的渲染缓存不得进入构建上下文、Git、发行包或 CI 附件；忽略规则和打包边界检查应一并维护。

## CI 与提交

`Verify container runtime` 使用 Compose 构建两层镜像，再以 `--no-deps` 执行断网 contracts。工作流不发布镜像，也不下载私有字体。正式 PR 和手动触发沿用既有门禁。

本机验收、上游兼容检查与托管 CI 是不同证据。PR 说明写明真实运行的命令、结果与未验证范围；没有观察到远端结果时，不写“CI 已通过”。涉及字体或模板的改动应记录字体清单和代表 PDF 的本地位置，附件不包含字体文件。

## 扩展安装包

写作模板 ZIP 可用于 `quarto use template` 和 `quarto add`。在验证镜像中打包：

```sh
docker compose -f .docker/compose.yaml run --rm --no-deps --user "$(id -u):$(id -g)" render \
  python3 scripts/verify.py --package-only --work-dir .work/release
```

目标目录须尚不存在。`.work/release/zufe-thesis.zip` 只包含写作模板、扩展、示例资源与许可证，不包含 Docker 工具、测试、私有字体或构建输出。打包通过不等于渲染验收通过。

Docker 构建已替代宿主机专用 TeX 安装器及对应安装模拟测试。写作功能测试、安装包边界测试、Git 忽略规则、上游来源信息、许可证和依赖锁仍予保留。
