# 常见问题

首次按 [README](../README.md#一快速开始) 的 Compose 命令构建并渲染，之后去掉 `--build`。输出在 `_output/`，环境与字体不安装到宿主机。

| 现象 | 处理方式 |
| --- | --- |
| 无法连接 Docker daemon | 启动可运行 Linux 容器的 Docker 引擎。 |
| Compose 不识别 `additional_contexts` 或构建依赖 | 使用 Docker Compose 2.22 或更新版本，并确认 BuildKit 可用。 |
| 找不到本地镜像 | 在渲染命令加入 `--build`，或先执行 `docker compose -f .docker/compose.yaml build`。 |
| 首次字体下载中断 | 用 `docker compose -f .docker/compose.yaml logs --tail 30 tex` 查看后台准备服务的原因；恢复网络后重新运行 `tex zufe-fonts bootstrap`，已有下载可续传，无需重建镜像。全部字体下载约 60.1 MB。 |
| 字体缓存核验失败 | 用 `tex zufe-fonts status` 查看缺项，再运行 `tex zufe-fonts bootstrap`；哈希异常时按报告定位文件，不修改清单绕过核验。 |
| 输出目录权限不足 | 渲染命令保留 `--user "$(id -u):$(id -g)"`，并确认当前用户能写入项目目录。 |
| 缺少宏包或 BibLaTeX/Biber 不兼容 | 修正基础镜像依赖并重建两层，不在日常容器中单独更新部分 TeX 包。 |
| 容器找不到文件 | 项目位于 `/work`，字体位于 `/fonts`；图片和文献优先使用项目内相对路径。 |
| `Invalid Date` | 使用 `date: "2026-06-01"` 和 `date-format: "YYYY年M月"`，自由文本填 `zufe-thesis.date-cn`。 |
| 文献为空、引用问号 | 检查 `.bib` 路径和文献键，查看 Biber 首个错误；不要重复加载 natbib 或 BibLaTeX。 |
| 缺字、分页不同 | 核对镜像标识、字体缓存清单与 `.quarto/fonts.used.json`，再检查 PDF；同名字体不一定是同一版本。 |
| 硕博的 `report-style` 无效 | 该选项仅用于本科，实践报告须设 `degree: bachelor`。 |
| 匿名稿仍有声明、扉页 | 这些页面按文档类型保留，见[匿名输出](options.md#匿名输出)。 |
| 新章节没有出现 | 在 `index.qmd` 加入对应 include，再渲染整篇。 |

表中的 `tex ...` 是 Compose 服务及其命令，完整示例：

```sh
docker compose -f .docker/compose.yaml run --rm tex zufe-fonts status
docker compose -f .docker/compose.yaml run --rm tex zufe-fonts bootstrap
```

## 是否需要自行安装或上传字体？

不需要。工具从固定远程来源取得九个指定字形，校验大小、SHA-256 与内部名称。直接下载的四个中文字体来自微软，LiSu 沿用既有仓库，Times 来自历史 corefonts 包，不下载 Windows ISO 或 FOD。来源与许可边界见[字体许可说明](font-licensing-review.md)。

完整字体缓存可以离线复用，更新镜像不会自动替换它。删除字体卷后需要重新联网准备；远程来源暂时不可用时，已有完整缓存仍可用，新环境需等待来源恢复。固定排版时保留同一套[字体文件与清单](font.md#缓存与核验)。

## 更新项目与扩展

更新前提交或备份论文内容与配置。独立字体卷不受重新克隆或镜像重建影响；更新后仍需核验字体并完整渲染。

已有 Quarto 项目单独更新扩展时，Quarto 会替换扩展目录。不要在扩展资源目录内保存个人字体或配置；个人设置写在项目配置或入口 YAML 中。

Quarto 扩展的 `@latest` 与省略版本会跟随仓库分支，不等同于最新 Release。需要固定排版基线时，保留具体版本 ZIP、镜像标识和字体清单。
