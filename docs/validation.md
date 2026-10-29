# 开发与验证

## 固定基线

- 上游：[ZUFE-Thesis v1.2.2](https://github.com/sqsssq/ZUFE-Thesis/tree/8a98f05c22fe463c3399badb5cb94dd2ab31317e)，提交 `8a98f05c22fe463c3399badb5cb94dd2ab31317e`。
- 仅支持 macOS；CI 固定 `macos-15`，不运行 Windows/Linux 矩阵。
- Quarto 1.10.18；CI 使用 Python 3.12.13、uv 0.12.5、校验 SHA-256 的 TinyTeX v2026.10 基础包，Action 固定提交。
- CI 的 TinyTeX 只用于隔离渲染验证，并非推荐给用户的安装链；通过不能证明 BasicTeX/MacTeX + Homebrew Biber 的真实安装流程通过。安装器 mock 测试同样只证明受控行为。
- CTAN 包在 CI 中更新；每次保存实际包版本与修订号。基础包固定不代表整个 TeX 包仓库冻结。

## 维护入口

| 文件 | 职责 |
| --- | --- |
| `_extensions/zufe-thesis/zufe.lua` | 参数校验、元数据映射、内容块提取、原生表格样式 |
| `_extensions/zufe-thesis/template.tex` | 上游页面编排、Quarto 支持、Windows 字体回退 |
| `_extensions/zufe-thesis/zufe-quarto.cls` | 上游 class，仅调整名称与资源路径 |
| `scripts/verify.py` | 安装、渲染、PDF 与负向检查 |
| `scripts/ci_tex.py` | 仅供临时 CI runner 安装 TeX；拒绝本机运行 |
| `_extensions/zufe-thesis/install-tex.sh` | macOS 系统 TeX、用户宏包与 Homebrew Biber 的检查及补包 |
| `_extensions/zufe-thesis/tex-packages.txt` | 包名、用途和资源探针；CI 安装全部包，macOS 只补必要缺项 |

```sh
uv run --locked --script scripts/verify.py
# 单场景调试；每次使用新的工作目录
uv run --locked --script scripts/verify.py --case master --work-dir .work/check-master
```

测试不会修改论文源文件。输出在 `.work/verification/artifacts/`；CI 保留 PDF、文本、元数据、LaTeX 日志、包版本及 JSON 报告。

## 验收范围

macOS 验收渲染本科毕业论文、专业实践 1/2、硕士、博士兼容模式及其匿名版本，共 10 个基础场景；另测参数开关、显式字体集、无效输入和资源缺失。

自动检查覆盖页序与页码、跨章编号、引用、脚注、跨页表格/算法、多个附录、三种 listings 样式、内嵌字体、身份字符串与 PDF 元数据，以及安装、更新、移除、模板初始化、含空格路径和子目录入口。

## v0.2.2 平台状态

- macOS、Quarto 1.10.18：使用本机 BasicTeX 2026、用户宏包目录和 Homebrew Biber 2.21；关闭 TinyTeX 优先选择与渲染自动补包。10 个基础模式、3 个额外参数场景、7 个负向测试及安装／更新／移除／模板渲染全部通过，共生成 14 份 PDF。
- 安装器：21 组行为测试通过，覆盖用户模式安装、格式生成、重复执行、只读检查、基础软件缺失、路径异常及编译失败。实际在用户树副本移除 `lipsum` 与数据库后，初始化、补装、检查及重复执行通过。
- 冷启动：保留系统 BasicTeX 与 Homebrew Biber，使用空白用户宏包、格式及缓存目录。脚本单次补齐 13 项必要包（实际安装 33 个包及依赖），生成用户格式；重复执行、检查和整篇示例渲染全部通过。未升级系统 TeX。
- 本机环境核对：系统与用户包版本清单、4,323 个个人宏包文件的 SHA-256、个人 XeLaTeX 格式文件均保持不变。示例 12 页与修改前同环境输出在 72 dpi 下逐像素一致；检查图表、公式及引用页面未见排版变化。
- 上述 v0.2.2 macOS 结果为既有验证记录，不是本次草案复跑结果。当前支持范围仅 macOS；Windows、Linux、WSL 不在维护与验收范围内。历史跨平台兼容代码保留不等于支持承诺。

后续验证见 [GitHub Actions](https://github.com/SeraphinaGlacia/ZUFE-Thesis-Quarto/actions)，版本变更与发布附件统一记录在 [Releases](https://github.com/SeraphinaGlacia/ZUFE-Thesis-Quarto/releases)。

本地 DEV-36 草案将 class 与硕博封面更新至上游 v1.2.2；class 仅重映射类名及资源路径，移除 Quarto 适配层额外匿名保护，由上游 class 统一决定匿名页面与占位符；不要求 PDF 作者等属性清空。上文 v0.2.2 验证及下文像素对照属于原 v1.2.1 基线，不能作为本草案通过证明。本草案尚未进行完整 Quarto PDF 渲染；必须重新执行 10 个模式、匿名封面身份／模板来源元数据检查及声明／扉页存在性检查、硕博封面占位符视觉检查、实名同环境前后对照后才能发布。

## 历史 v1.2.1 同环境上游对照（2026-10-28）

macOS，Quarto 1.10.18、TeX Live 2026、Biber 2.21；上游只替换示例信息，使本科封面、声明和双语摘要与扩展示例内容相同。两者完整编译后，以 72 dpi 栅格化比较。

| 检查 | 结果 |
| --- | --- |
| 页面、图片、字体资源 | 25 个文件与上游逐字节相同 |
| class 差异 | 仅类名称与资源路径 |
| 封面、声明、双语摘要 | 各 501,832 像素，差异均为 0 |
| 示例正文、目录、文献、附录、致谢 | 人工检查字体、编号、分页和引用；未发现裁切或重叠 |

为保持上游效果，适配层恢复目录标题和断行容差，将原生 QMD 引用映射为带方括号的上标，并为普通表格局部设置 5 号宋体与 1.5 倍行距。

## 发布约定

每次 Release 上传与对应 tag 一致的 `zufe-thesis.zip`，维护 `releases/latest/download/zufe-thesis.zip` 这一固定安装入口。文档改动无需重发版本；新增可分发脚本在下一次版本中发布，不覆盖旧 tag 的源文件安装包。
