# 企业内部部署与集成指南（Deployment Guide）

> **本文档面向谁？**
> 负责把 `byd-poster-maker`（办公海报制作 Skill）集成到公司内部桌面智能体客户端、并在纯内网环境部署上线的研发/运维/中台同学。
>
> **核心结论**：这套 Skill 已经做完 99% 的纯内网适配（0 外网依赖、自带 4 款商用字体 + 40 张精选底图 + 8 张 6 宫格选版图 + 零依赖二维码生成）。**上线前你只需要改 2~3 个地方，10 分钟即可跑通。**

---

## 一、总览：到底要改哪些地方？

先看这张「红绿灯改动清单」，心里有数，不会漏改也不会多改：

| 级别 | 模块 / 文件 | 要改什么 | 耗时 |
| :--- | :--- | :--- | :--- |
| 🔴 **必改 1** | [`SKILL.md`](../SKILL.md)（第 11–12、61、63、79–80 行） | 把 `{{TOOL_VLM_INSPECT}}` 和 `{{TOOL_IMAGE_GENERATE}}` 替换为你们桌面客户端的**真实内置工具名** | 2 分钟 |
| 🔴 **必改 2** | [`SKILL.md`](../SKILL.md)（第 41、89 行） | 核对聊天框展示图片的 **Markdown 路径格式**（相对路径 / 绝对路径 / `file:///`）是否匹配你们前端渲染器 | 2 分钟 |
| 🔴 **必改 3** | 本机 / 客户端内置 Python 环境 | 确保内网运行环境装有 `Python 3.10+` 和 `playwright` 包（**不需要**下载 Chromium，自动复用员工电脑的 Edge/Chrome） | 5 分钟 |
| 🟡 **按需改** | `assets/curated_heroes/`、`assets/fonts/`、品牌 Logo | 后续替换官方品牌 Logo、增删精选底图或自定义字体（详见第四节） | 按需 |
| 🟢 **不用动** | `scripts/`、`references/`、`template_library/` | 核心引擎、5 维硬检、多轮 Patch 状态机、16 套模板均已纯内网就绪，**直接原样打包即可** | 0 分钟 |

---

## 二、必改项详解（照着做就行）

### 必改项 1：替换 `SKILL.md` 中的 2 个宿主内置工具占位符

因为公司桌面智能体自带了多模态视觉模型（内部 `Qwen-VL`）和文生图模型（内部 `Qwen-Image 2.1`），本 Skill **没有**自己写外部 HTTP 请求脚本，而是直接复用客户端宿主暴露给大模型的工具。

打开 [`SKILL.md`](../SKILL.md)，全局查找并替换以下 2 个占位符：

| 占位符 | 出现位置 | 作用 | 替换为（示例） |
| :--- | :--- | :--- | :--- |
| `{{TOOL_VLM_INSPECT}}` | 第 11、61、79、80 行 | 第四步看图质检（检查文字碰撞、对比度、底图畸变）+ 参考图取色 | 你们客户端里调用 `Qwen-VL` 看图的真实工具名，例如 `view_image` / `read_image` / `vlm_inspect` |
| `{{TOOL_IMAGE_GENERATE}}` | 第 12、63 行 | Phase 2 可选增强：用户明确要求「实时 AI 重画一张全新底图」时调用 | 你们客户端里调用 `Qwen-Image 2.1` 的真实工具名，例如 `generate_image` / `text_to_image` |

**替换前后示例（以 `SKILL.md` 第 8–12 行为例）：**

```markdown
<!-- 替换前 -->
| **`{{TOOL_VLM_INSPECT}}`** | 多模态视觉质检工具... | 内部 `Qwen-VL` |
| **`{{TOOL_IMAGE_GENERATE}}`** | 文生图工具... | 内部 `Qwen-Image 2.1` |

<!-- 替换后（假设客户端真实工具名分别叫 inspect_image 和 qwen_image_gen） -->
| **`inspect_image`** | 多模态视觉质检工具... | 内部 `Qwen-VL` |
| **`qwen_image_gen`** | 文生图工具... | 内部 `Qwen-Image 2.1` |
```

> **💡 如果上线初期还没接入 `Qwen-Image 2.1` 怎么办？**
> 完全不影响上线！直接把 `SKILL.md` 第 63 行标成暂不启用即可。Skill 内置的 **40 张离线精选底图（8 大场景 × 5 种风格）** + **纯前端高定引擎** 已经覆盖 95% 的办公海报场景，且 0 等待、0 失败率。

---

### 必改项 2：确认聊天框图片展示的 Markdown 路径格式

本 Skill 在两个节点会直接往用户聊天框里发图片：
1. **第一步选版时**（[`SKILL.md`](../SKILL.md) 第 41 行）：发 6 宫格选版图 `picker.png`
   ```markdown
   ![<场景名>选版速览](<SKILL_ROOT>/template_library/<scenario_id>/picker.png)
   ```
2. **第四步成品交付时**（[`SKILL.md`](../SKILL.md) 第 89 行）：发最终高清海报 `poster_vN.png`
   ```markdown
   ![成品海报](<绝对路径>/workspace/<session_id>/poster_vN.png)
   ```

**部署前务必和桌面客户端前端同学确认一件事**：你们的聊天气泡 Markdown 渲染器，识别本机图片要用哪种路径写法？

| 你们客户端的支持方式 | `SKILL.md` 第 41 行 & 第 89 行怎么改 |
| :--- | :--- |
| **情况 A：支持本机绝对路径**（如 `D:/skills/byd-poster-maker/...`） | 把 `<SKILL_ROOT>` 写明为当前 Skill 安装目录的绝对路径（用正斜杠 `/`），无需大改 |
| **情况 B：必须带 `file:///` 协议头** | 改成 `![成品海报](file:///D:/.../poster_vN.png)` |
| **情况 C：只支持相对工作区路径** | 改成 `![成品海报](./workspace/<session_id>/poster_vN.png)`，并确保选版图路径也在前端可访问的静态根目录内 |

> **⚠️ 特别提醒**：如果桌面客户端的 Markdown 图片加载有「安全白名单目录限制」（比如只允许加载用户工作区内的图片，不允许加载 Skill 安装目录里的 `template_library/*/picker.png`），只需在第一步指令里加一句：**先把 `picker.png` 复制到 `workspace/<session_id>/picker.png`，再用 Markdown 展示工作区里的这份拷贝**，即可绕开目录权限限制。

---

### 必改项 3：准备纯内网 Python 运行环境

Skill 的所有脚本都放在 `scripts/` 目录下，依赖极其精简：

1. **Python 版本**：`Python 3.10` 及以上（推荐 `3.10 ~ 3.12`，已在 `3.14` 实测通过）。
2. **第三方 Python 包（仅 1 个核心运行依赖）**：
   - `playwright`：用于驱动员工电脑上自带的 Edge/Chrome 把 HTML 渲染成高清 PNG 并做 5 维 DOM 硬检。
   - *（可选）* `Pillow`：仅当你后续要自己重新拼装 6 宫格 `picker.png` 时才需要；**日常用户出海报完全不需要 Pillow**。
3. **浏览器（零下载，免 200MB 安装包）**：
   - **千万不要**在内网跑 `playwright install chromium`！
   - [`scripts/render_and_inspect.py`](../scripts/render_and_inspect.py) 第 19–26 行已经写好了自动扫描逻辑，会按顺序自动寻找员工电脑自带的浏览器：
     ```python
     BROWSER_CANDIDATES = [
         r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe",
         r"C:\Program Files\Microsoft\Edge\Application\msedge.exe",
         r"C:\Program Files\Google\Chrome\Application\chrome.exe",
         r"C:\Program Files (x86)\Google\Chrome\Application\chrome.exe",
         "/Applications/Microsoft Edge.app/Contents/MacOS/Microsoft Edge",
         "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome",
     ]
     ```
   - 比亚迪员工电脑（Windows 10/11）默认 100% 预装了 Microsoft Edge，开箱即用。如果某些特殊镜像把浏览器装在自定义盘符（如 `D:\Software\Edge\msedge.exe`），把它加进上述列表即可。

**内网离线安装 `playwright` 的标准做法：**

```powershell
# 1. 在有外网的打包机上下载离线 wheel 包（含依赖，不含浏览器二进制）
pip download playwright -d ./offline_wheels --only-binary=:all:

# 2. 拷进内网目标机 / 客户端内置 Python 环境离线安装
pip install --no-index --find-links=./offline_wheels playwright
```

---

## 三、目录打包清单（哪些要打包发给客户端？）

把本仓库放入桌面智能体的 Skill 目录（例如 `<AgentSkillsDir>/byd-poster-maker/`）时，**只需要打包以下运行时必需文件**（总体积约 **60 MB**，其中字体 42 MB + 40 张精选底图 12.7 MB + 模板选版图 8 MB）：

```text
byd-poster-maker/
├── SKILL.md                  ✅ 必须（已替换完 2 个工具占位符）
├── references/               ✅ 必须（4 份设计/文案/积木/视觉规范）
├── scripts/                  ✅ 必须（6 个核心脚本；rebuild_6grid_pickers.py 为维护工具可选）
├── assets/
│   ├── fonts/                ✅ 必须（4 款免费商用离线字体，无外网也能出高级字体）
│   ├── curated_heroes/       ✅ 必须（40 张去科幻化精选底图 + manifest.json）
│   └── css/                  ✅ 必须（基础样式参考）
└── template_library/         ✅ 必须（8 场景 × 16 套模板 + 8 张 6 宫格 picker.png + manifest.json）
```

**以下目录仅供开发与文档查阅，客户端发版时可排除以减小包体积：**
- `docs/`（架构文档、讲解页、本文档）
- `tests/`（自动化测试脚本与 50 条评测集，建议仅在 CI/上线前验收阶段运行）
- `workspace/`（用户运行时临时会话目录，按会话自动生成，不要把测试垃圾打进发版包）

---

## 四、后续按需定制（不用改代码就能运营升级）

上线后如果业务方提出美化或品牌需求，按下面对应位置改即可：

### 1. 替换或新增离线精选底图（8 场景 × 5 风格）
- **文件位置**：`assets/curated_heroes/<场景目录>/` 和 [`assets/curated_heroes/manifest.json`](../assets/curated_heroes/manifest.json)
- **怎么改**：
  1. 用同名 `.jpg`/`.png` 直接覆盖对应图片（推荐 16:9 横图，尺寸 `1600×900` 左右，单张 `< 500 KB`，**画面内不要带任何文字或水印**）；
  2. 如果改了风格名称或色调（`light`/`dark`），同步修改 `assets/curated_heroes/manifest.json` 里对应条目；
  3. 运行一键刷新脚本，自动重拍并拼装最新的 6 宫格选版图 `picker.png`：
     ```powershell
     python scripts/rebuild_6grid_pickers.py
     ```

### 2. 增加企业专属字体
- **文件位置**：`assets/fonts/`
- **怎么改**：把新的 `.woff2` 或 `.ttf` 字体文件直接丢进 `assets/fonts/`。[`scripts/font_loader.py`](../scripts/font_loader.py) 会自动扫描挂载。
- **版权红线**：当前内置的 4 款字体（得意黑、思源黑体、思源宋体、Barlow Condensed）均为 **SIL OFL 1.1 免费商用**。若后续加入方正、汉仪、微软雅黑等商业字体，请先确认集团已采购对应商用授权。

### 3. 接入集团及子品牌官方矢量 Logo
- **现状**：目前严格遵守「中台通用去部门化」规则，绝不默认写死任何部门名称或假 Logo。
- **扩展方式**：若品牌部后续提供官方 SVG（比亚迪、王朝、海洋、腾势、方程豹、仰望、弗迪等），可新建 `assets/logos/` 目录存放，并在 `scripts/render_template.py` 的 `masthead` 区域增加按 `brand.brand_mark` 匹配内联 SVG 的逻辑。

### 4. 调整会话工作区路径
- 默认状态文件与输出图片放在 `workspace/<session_id>/`。
- 如果你们桌面智能体每个对话已经有固定沙箱目录（如 `%TEMP%/agent_sessions/<conv_id>/`），可在 `SKILL.md` 第 31 行将 `workspace/<session_id>` 统一替换为你们客户端约定的会话目录变量。

---

## 五、上线前 5 步实操验收清单

部署到内网测试机后，按以下 5 步逐项打勾，全部通过即可全员灰度发布：

- [ ] **第 1 步：验证纯内网断网可用**
  拔掉网线或切到纯内网，运行核心自动化测试套件（全部 `PASS` 且 `issues=0`）：
  ```powershell
  python tests/test_step1_renderer.py
  python tests/test_step2_template_engine.py
  python tests/test_step3_patch_engine.py
  python tests/test_phase1_5_upgrades.py
  python tests/test_phase2_visual_pack.py
  python tests/run_e2e_suite.py
  ```
- [ ] **第 2 步：验证 `SKILL.md` 占位符已清零**
  在 `SKILL.md` 中搜索 `{{TOOL_`，确认返回 **0 条匹配**（全部已替换为真实工具名）。
- [ ] **第 3 步：在桌面智能体中实测「首次出图 + 6 宫格选版」**
  输入一句：`帮我们弗迪电池工艺工程部做一张内部招聘海报，招电芯工艺工程师 3 名，地点深圳坪山，联系邮箱 hr@example.com`
  - 检查 1：AI 是否先提炼文案并在聊天框**清晰显示出 6 宫格 `picker.png`**？
  - 检查 2：回复 `2` 后，AI 是否用对应精选底图出图，并在聊天框直接展示高清成品 PNG？
  - 检查 3：成品中**没有**出现「大数据管理部」「AI研发中心」，也**没有**硬塞假二维码？
- [ ] **第 4 步：实测「多轮无损微调 + 回滚」**
  接着输入：`把地点改成西安高新，再加个扫码投递二维码，链接 https://careers.example.com`
  - 检查：AI 是否在 2 秒内只改文字和加二维码，**底图和整体版式保持锁版不变**？
  - 再输入：`回退到上一版` → 确认能精准退回无二维码版本。
- [ ] **第 5 步：实测「长尾非标画幅」**
  输入：`做一张 16:9 会议室大屏欢迎页，主题：2026 供应链数字化季度复盘会，3 个核心数据指标`
  - 检查：是否自动调用 `compose_blocks.py` 输出 `1920×1080` 横屏海报且无文字溢出、无单字寡行。

---

## 六、常见部署问题排障（FAQ）

| 现象 | 常见原因 | 解决办法 |
| :--- | :--- | :--- |
| **聊天框里图片裂开，显示不出 `picker.png` 或成品图** | 客户端前端不认当前路径格式，或拦截了 Skill 安装目录的图片读取 | 对照本文「必改项 2」，确认客户端需要绝对路径、`file:///` 还是工作区相对路径；若拦截安装目录，让 Agent 先把 `picker.png` 复制到当前会话目录再输出 Markdown |
| **报错 `No local Edge/Chrome browser found`** | 目标机器浏览器装在非标准路径（或未装 Edge/Chrome） | 查出本机 `msedge.exe` / `chrome.exe` 的实际路径，加到 `scripts/render_and_inspect.py` 的 `BROWSER_CANDIDATES` 列表顶部 |
| **报错 `Executable doesn't exist at ...\ms-playwright\chromium`** | 没有走本机浏览器回退，直接触发了 Playwright 默认 Chromium | 检查 `find_local_browser()` 是否返回了有效路径；确保运行的是最新版 `scripts/render_and_inspect.py` |
| **中文标题变回了普通宋体/黑体，没有得意黑/思源高级感** | `assets/fonts/` 文件夹漏打包，或者路径包含特殊字符导致 `file:///` 加载失败 | 确认 `assets/fonts/` 下 4 个字体文件完整存在（共约 42 MB）；检查生成 HTML 中 `@font-face` 的 `file:///` 路径是否可正常访问 |
| **DOM 报告出现 `externalUrlsBlocked`** | 自由写码分支中大模型偷偷写了 Google Fonts 或外网图片链接 | 这是硬检保护生效的正常拦截！Agent 会根据规则自动删掉外链并改用本地字体/SVG 后重跑，无需人工干预 |
| **大模型改 2 个字却把整张海报重画了** | 会话工作区每次都新建了随机目录，导致 `poster_state.json` 没被复用 | 确保同一对话多轮交互时使用同一个 `<session_id>` 目录，让第一步能检测到已存在的 `poster_state.json` |
