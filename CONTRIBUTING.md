# 开发与验收

在仓库根目录构建镜像，并执行无需私有字体的契约检查：

```sh
docker compose -f .docker/compose.yaml build
docker compose -f .docker/compose.yaml run --rm --no-deps --user "$(id -u):$(id -g)" render \
  bash scripts/check.sh --contracts
```

完整验收会先准备字体，再断网检查实际 PDF 与扩展生命周期；报告在 `.work/checks/run.*/artifacts/`，代表性 PDF 仍需目视检查：

```sh
docker compose -f .docker/compose.yaml run --rm --user "$(id -u):$(id -g)" render \
  bash scripts/check.sh
```

生成写作模板 ZIP，目标目录须尚不存在：

```sh
docker compose -f .docker/compose.yaml run --rm --no-deps --user "$(id -u):$(id -g)" render \
  python3 scripts/verify.py --package-only --work-dir .work/release
```

提交变更时说明实际验证范围；TeX 层变更同时检查上游，字体获取变更检查空卷启动与离线复用，依赖变更同步 `scripts/verify.py.lock`，私有字体及包含它们的缓存不得进入 Git、镜像或发行包。
