# ZUFE-Thesis-Quarto 官网维护

本文件适用于 `gh-pages`。GitHub Pages 直接发布分支根目录，域名为 [quarto.glacia.fun](https://quarto.glacia.fun)。保留 `CNAME` 和 `.nojekyll`。官网改动留在这个分支，不顺带修改扩展的 `main`、发布流程或 Release。

## 先看学生能否顺利完成任务

- 主要读者是第一次使用 Quarto 的学生。首页让人看懂效果、找到下载入口，快速开始带人走到首次导出，参考文档方便按问题查语法。示例要能直接复制，尽量让源码、讲解和真实 PDF 效果互相对应。
- 优先考虑中国大陆普通网络下的首屏、跳转后看图和模板下载。沿用静态 HTML、CSS 和 JavaScript。评估提速时，分开测 HTML 首字节、图片请求和图片可见时间。优先选无需额外注册、备案或客户端配置且有回退的方案。
- `index.html`、`guide.html`、`docs.html` 共用 `css/base.css` 和 `js/main.js`。共用资源有变动时，核对三页的引用和缓存版本。页头的 `.brand-version` 由共用脚本异步查询最新正式 Release，GitHub 直连失败时改走 GH-Proxy。三页共用一小时的浏览器本地缓存。查询失败保留上次成功的版本，无缓存或关闭脚本时显示“正式版”。

## 截图与加速线路

- 新截图先把原件保存到 `assets/original/`，保留已有原件。展示用 WebP 单独放在 `assets/`，优先保证小字和细线清晰。大幅截图按显示宽度提供候选图，参考 `vscode-preview` 的 800、1400、2800 像素三档。保留宽高、替代文本及匹配的 `sizes`。
- 正文截图和页脚徽章用 `<picture data-accelerated>`。页脚保留 SVG 矢量格式，导航标志、站点图标和下载小图标继续走站内路径。不要把归档 PNG 作为展示图。
- 按现有 `<source media="(scripting: enabled)">` 写主线路。地址由 `https://gh-proxy.org/` 加上本仓库的 GitHub Raw 地址组成。用**已推送且包含该文件的完整提交 SHA** 固定版本。换图时先确认对应提交可取到新文件，再同步用到它的页面和各尺寸地址。单纯改文案无需刷新图片 SHA。
- 保留 `<img>` 的 `./assets/…` 相对路径及本地 `srcset`。脚本关闭时也要能看图。加载失败或超时由 `js/main.js` 依次切到 `ghfast.top`、本站同一份 WebP 或 SVG。当前超时为 6 秒。切换时整组替换候选图，避免屏幕旋转后又选回失效地址。
- 保留分批加载。正文首图用 `eager` 和高优先级，其余正文图随后主动加载，页脚徽章最后加载。目录跳转、直达锚点和靠近视口的图片可以提前。避免让读者滚到图片前才开始请求，也避免页脚与首图抢带宽。

## 模板下载

- 保留首页“下载模板”按钮和快速开始的下载入口。桌面和触屏都先点击展开，再点击选线路。悬停不展开，展开不自动下载。保留键盘操作、退出和点外部关闭。
- 菜单依次为“国内加速（推荐）” GH-Proxy、“国内备用” GHFast、“官方直连” GitHub。前两项用闪电，官方用 GitHub 标志，三行字号和图标对齐。
- 代理只用于菜单中的加速下载。HTML 后备链接、`quarto use template` 的展示文本和复制内容都保留 GitHub 官方 `releases/latest/download/zufe-thesis.zip` 地址。

## 样稿预览

首页预览在新标签页静默打开浏览器原生 PDF 阅读器。点击后才为 PDF 单独查询 GitHub 最新正式 Release，按 `zufe-thesis-example-<tag>.pdf` 选取附件，用 GitHub 返回的 SHA-256 校验加速站文件。预览不使用页头缓存或代理提供的校验值，不将 PDF 存进 `gh-pages`。验证时区分真实 Release 与模拟换版。

## 视频演示

- “观看演示视频”与 PDF 入口同在效果图下，共享倾斜动画，不标时长。点击后在新标签页打开 `watch/`，用浏览器原生控件播放完整版。首页不查询视频版本或预取视频。
- 换片时在组织的 `zufe-thesis-toolkit/.github` 仓库用新标签发布正式 Release，设为 Latest，附上 `ZUFE-Thesis-Quarto.mp4`。如需中文字幕，同一版附上 `ZUFE-Thesis-Quarto.vtt`。无需改官网，MP4 不进官网分支。站内 `watch/full.vtt` 仅供摘要匹配的原始成片使用。
- 每次打开播放器时解析最新正式 Release，若当版无同名视频，再从近期正式发布中找。播放和切换线路使用同一版的下载地址与附件 ID。接口不可用或关闭脚本时使用 `releases/latest/download/` 后备链接。验证换版时检查新旧标签页、字幕和附件 ID，区分模拟数据与实际发布。
- 默认依次尝试 GHFast、GH-Proxy、GitHub 直连。GH-Proxy 通过附件 API 读取，限于 `watch/` 的 Service Worker 传递 Range 并指定二进制响应。不能使用 Service Worker 时跳过该线路。验证时分别打开 `watch/?route=ghfast` 和 `watch/?route=gh-proxy` 锁定单条线路，再用 `watch/` 检查故障切换和续播。

## 快速开始与参考文档

- 两页一起检查。电脑端保留 225 px 目录，页头和文档容器与首页页头共用 `css/tokens.css` 中的 `--container-docs`（1340 px）。宽度不超过 860 px 时切换为抽屉目录和单栏内容。
- “填写封面资料”和“封面与元字段”的左侧 `index.qmd` 必须顶格。保留 `.code-body.cover-metadata` 的 `justify-content: flex-start`，YAML 字段与分隔符对齐。允许下方留白。分章 `include` 示例和注释放在分章说明里，不移到封面框内。
- 保留原版标志及完整花瓣。讲解浮框要靠近对应语法，能看出哪部分代码对应右侧哪一处排版。复制结果不混入行号、按钮或浮框文字。

## 验证与交付

在仓库根目录运行 `python3 -m http.server 8000 --bind 127.0.0.1` 即可预览。按改动范围检查以下项目。

- 改布局时先看本地实图。对照桌面、平板横竖屏和手机，重点检查两页封面顶格、目录切换、图片清晰度、浮框遮挡和横向溢出。
- 改资源或下载时，验证正常加载、主线路失败、双线路失败、关闭脚本、直达锚点和切换屏宽。检查页脚 SVG、三条下载目标与实际复制的命令。用国内 Windows 或 iPad 实测时注明网络和设备，模拟失败只能证明回退逻辑。
- 区分本地草案、提交、推送、Pages 部署和真机验收。只要求草案时保留在本地。发布后核对部署提交与线上文件，只报告实际验证过的结果。
