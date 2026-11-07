# 开发与验收

在 [Docker 开发容器](docs/docker.md)的项目根目录执行：

```sh
bash scripts/check.sh --contracts  # 契约检查
bash scripts/check.sh              # 完整 PDF 与扩展生命周期验收
python3 scripts/verify.py --package-only --work-dir .work/release
```

打包目标目录须尚不存在；报告在 `.work/checks/run.*/artifacts/`，代表性 PDF 需目视检查。依赖变更同步 `scripts/verify.py.lock` 并重建镜像；字体获取变更检查首次构建和[断网渲染](docs/docker.md#断网验收)。提交时说明验证范围，不将字体及其缓存放入 Git 或源码包，不发布含字体的镜像及构建缓存。CI 仅在临时 runner 构建和检查。
