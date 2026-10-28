# 开发与验证

## 固定基线

- 上游：[ZUFE-Thesis v1.2.1](https://github.com/sqsssq/ZUFE-Thesis/tree/c77b62afe0884eb77bde6b1c85f14f60aa5d3f85)，提交 `c77b62afe0884eb77bde6b1c85f14f60aa5d3f85`。
- Quarto 1.10.18；CI 使用 Python 3.12.13、uv 0.12.5、校验 SHA-256 的 TinyTeX v2026.10 基础包，Action 固定提交。
- CTAN 包在 CI 中更新；每次保存实际包版本与修订号。基础包固定不代表整个 TeX 包仓库冻结。

## 维护入口

| 文件 | 职责 |
| --- | --- |
| `_extensions/zufe-thesis/zufe.lua` | 参数校验、匿名字段、内容块提取、原生表格样式 |
| `_extensions/zufe-thesis/template.tex` | 上游页面编排、Quarto 支持、Windows 字体回退 |
| `_extensions/zufe-thesis/zufe-quarto.cls` | 上游 class，仅调整名称与资源路径 |
| `scripts/verify.py` | 安装、渲染、PDF 与负向检查 |
| `scripts/ci_tex.py` | 仅供临时 CI runner 安装 TeX；拒绝本机运行 |
| `_extensions/zufe-thesis/install-tex.sh` | 用户手动检查或预装 TeX 宏包 |
| `_extensions/zufe-thesis/tex-packages.txt` | 用户安装器与 CI 共用的宏包清单 |

```sh
uv run --locked --script scripts/verify.py
# 单场景调试；每次使用新的工作目录
uv run --locked --script scripts/verify.py --case master --work-dir .work/check-master
```

测试不会修改论文源文件。输出在 `.work/verification/artifacts/`；CI 保留 PDF、文本、元数据、LaTeX 日志、包版本及 JSON 报告。

## 验收范围

每个平台渲染本科毕业论文、专业实践 1/2、硕士、博士兼容模式及其匿名版本，共 10 个基础场景；另测参数开关、显式字体集、无效输入和资源缺失。

自动检查覆盖页序与页码、跨章编号、引用、脚注、跨页表格/算法、多个附录、三种 listings 样式、内嵌字体、身份字符串与 PDF 元数据，以及安装、更新、移除、模板初始化、含空格路径和子目录入口。

## v0.2.1 平台状态

- macOS、Quarto 1.10.18：10 个基础模式、3 个额外参数场景、7 个负向测试及安装／更新／移除／模板渲染全部通过，共生成 14 份 PDF。使用独立 TinyTeX-0 v2026.10，关闭个人宏包目录与 Quarto 自动补包；渲染前后 178 条包记录完全一致。
- 安装器：12 项行为测试、真实宏包安装后的检查与重复运行通过。空白环境的旧基础工具需先更新 `tlmgr` 与 `texlive-scripts`、重建 XeLaTeX 格式；手动恢复步骤见 [FAQ](faq.md#宏包预装可选)。脚本不自动升级整套环境，新增格式文件缺失检查，避免只凭包清单误报可用。
- Windows / Linux：当前版本尚未完成验证。初轮 CI 发现的问题已修正，远端重跑受 GitHub 账户付款/额度限制，初始发布不作三平台验证通过的声明。

后续验证见 [GitHub Actions](https://github.com/SeraphinaGlacia/ZUFE-Thesis-Quarto/actions)，版本变更与发布附件统一记录在 [Releases](https://github.com/SeraphinaGlacia/ZUFE-Thesis-Quarto/releases)。

已核对上游 v1.2.2（`8a98f05c22fe463c3399badb5cb94dd2ab31317e`）：学校代码、学院／专业、来源元数据、封底和致谢的匿名修复均由现有适配层覆盖，无新增参数或资源依赖。保留 v1.2.1 基线及现有排版；本扩展另清理 PDF 作者并省略匿名声明／扉页。

## 同环境上游对照（2026-10-28）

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
