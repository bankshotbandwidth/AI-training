# AGENTS.md — v5.3 企业办公海报 Skill 开发指南

## v5.3 当前基线

正式发布分支为 `main`，架构来源为 `exp/v4-architect`。当前使用 `SKILL.md` + `scripts/poster_cli.py` + JSON 声明式编译流程，遵循「物理底线确定性自愈 + 极简信息留白（一事实只出现一次）+ 首版 `read_image` 看图审稿」的弹性设计准则。检索范围为 01~11（内置多层意图路由、数字词界保护与 `--has-portrait` 人像柔焦留白权重），经感知哈希去重合并后共 **264 张真实唯一底图**，内置 14 套解耦情绪色板（含节庆宣纸朱砂 `14_festive_vermilion`）。编译器与浏览器裁判强制执行**业务事实与附件完整性契约（`#poster-fact-contract`）**、**真实像素对比度内存自愈**、**容器内聚时间轴（零跨区穿字）**及 **`S3` 侧栏去雾单列自适应**。运行时两份清单、场景速览墙、选型双墙与实际图片必须同步。

- 维护规则、测试顺序和安装目录见 [开发交接](docs/HANDOFF.md)。执行全部六套测试，核对 [部署指南](docs/DEPLOYMENT_GUIDE.md)。
- 发行包为 `dist/byd-poster-maker-v5.3.zip`，顶层目录 `byd-poster-maker-v5/`。打包脚本为 `tests/test_v4_golden_e2e_and_pack.py`，包须小于 100,000,000 字节（轻压后目标 `~80–85 MB` 安全区）。每次重打自动更新 `.sha256` 校验文件并通过独立解压验证。
- 仅提交相关路径。保留离线约束、授权品牌、用户事实、隐私、静态扫描及日志要求。下方 v2/v3 的历史入口、版本号、测试、交互、分支与打包路径仅供维护历史版本时查阅。

---

## 历史指南 · `byd-poster-maker-v3` 开发与桌面智能体体验优化指南

> 本文档为所有在本仓库协作的 AI Coding Agent 与研发同学提供统一的上下文、红线约束、验证标准与 Git 提交规范。**当前 v3 离线程序化视觉增强版（`byd-poster-maker-v3`，分支 `exp/v3-procedural`）为最新演进分支**，v2 灵活画布基线保留在 `exp/v2-canvas`，v1 历史基线保留在 `main`。

---

## 1. 项目定位与当前阶段目标

- **归属部门**：比亚迪大数据中台管理部门
- **项目名称**：`byd-poster-maker-v2`（企业级纯内网离线办公海报制作 Skill · v2 灵活画布主版本）
- **服务对象**：全集团各事业部及子品牌（王朝、海洋、腾势、方程豹、仰望、弗迪、研究院、职能部门等）的通用中台能力
- **目标宿主**：公司内部桌面智能体（参考/基于 **DeerFlow** 架构，运行于 Linux/Docker 容器或桌面沙箱，具备多轮会话工作区、工具调用与前端 Markdown 渲染能力；主力轻量模型如 `DeepSeek-V2.5-Flash`，生图支持 `text2img-drawer`）
- **GitHub 仓库**：`https://github.com/bankshotbandwidth/AI-training`（**当前 v2 主开发分支 `exp/v2-canvas`**；v1 历史基线在 `main`）
- **当前阶段核心目标**：
  面向内部桌面智能体真实办公场景，基于「**稀缺离线资产 + 极简原子工具 + 自由 HTML/CSS 画布 + 强 DOM 物理裁判**」架构，持续优化端到端交互体验、轻量模型审美下限、Linux 容器稳定性与排版质量，并以小步高频的方式验证并提交至 `exp/v2-canvas`。

---

## 2. 核心架构与目录速查

v2 双通道执行链路：
- **通道 A（默认主力 · 自由画布通道）**：`canvas_tools.py` 离线原子工具（底图列表与拼图拷贝 / WCAG 自动取色 / 本地 WOFF2 字体 / 离线 SVG 二维码 / Opt-In 品牌 VI / `clean-image` 一键去水印）→ 大模型遵循 `SKILL.md` 排版底线编写自包含 HTML/CSS（`draft_vN.html`）→ `render_and_inspect.py` 离屏 `@2x` 渲染（可选 `--jpg` 群发压缩版）+ 强 DOM/寡字/小字/防重硬检 → **`read_image` 多模态视觉终检（不阻塞导出）** → 多轮基于 `draft_vN.html` 局部精修并统一输出至 `poster_final.png`。
- **通道 B（可选快车道 · Fast Path）**：常规 `9:16` 竖版、条目 ≤ 4 条、无讲师/奖品附图且需 `2×3` 多方案选版时，可复用 `multi_variant.py` + `patch_poster.py`；超出固定原型后直接读 `poster.html` 平滑转入通道 A 精修。

| 路径 | 职责说明 |
| :--- | :--- |
| `SKILL.md` | **核心 Agent Skill 指令**（内网发行版，体积严格 `< 7500 bytes`，直接面向桌面智能体执行） |
| `scripts/canvas_tools.py` | **核心原子工具箱**：`list-heroes --copy-sheet`、`palette`、`mood-palette`、`list-recipes`、`font-css`、`qrcode`、`brand`、`portrait-cutout`、`clean-image`、`chart`、`gen-hero` |
| `scripts/procedural_graphics.py` | **v3 纯 Python 离线程序化视觉引擎**：精确矢量 SVG 数据图表（`donut`/`bar`/`kpi`/`radar`）+ 毫秒级影棚程序化底图（`aurora_silk`/`glass_prism`/`ink_wash`/`topo_grid`/`festive_bokeh`，WCAG 亮度校准 + 无暗边模糊 + 微噪点纸纹） |
| `scripts/render_and_inspect.py` | 离屏 `@2x` 渲染（内置 Linux 容器安全启动参数、`--jpg` 群发导出、超时结构化报错与强清理）+ 强 DOM 裁判（含 `IMAGE_DISTORTED`、`data-allow-dup` 豁免、`FONT_TOO_SMALL`、`CANVAS_AUTO_EXPANDED`、`pngWidth/Height`） |
| `scripts/color_extractor.py` | `<30ms` 离线底图自动取色（WCAG AA + 黄绿发脏色相校正 + `badge_accent`）+ 安全留白区检测 |
| `scripts/brand_vi.py` | 7 大子品牌 Opt-In 标准色板与深浅双底色 URL 编码矢量 SVG Logo |
| `scripts/font_loader.py` | 8 套本地免费商用 WOFF2/TTF 字体自动加载器（已移除优设标题黑，保留得意黑，`--font-impact` 兼容回退思源黑体） |
| `scripts/make_qrcode.py` | 零三方依赖纯 Python 离线矢量 SVG 二维码生成器 |
| `scripts/layout_archetypes.py` / `multi_variant.py` / `compose_blocks.py` / `patch_poster.py` | 通道 B 快车道原型、2×3 选版矩阵与增量 Patch 引擎（兼容复用） |
| `references/` | 文案规则、画幅与乐高规范、AI 视窗规范与标准 JSON 示范 |
| `assets/curated_heroes/` | 120 张（8 场景 × 15 风格）离线无字底图 + `manifest.json` + 8 张 15 图速览墙（`heroes_sheet.jpg`） |
| `assets/fonts/` & `assets/brands/` | 8 套 WOFF2/TTF 商用免费字体；7 大品牌 14 份双底色矢量 SVG |
| `docs/ISSUE_FIX_LOG.md` | 问题追踪与复盘日志（按 `ISS-001` 递增记录现象、根因、修复方案、验证与预防措施） |
| `docs/HANDOFF.md` & `docs/DEPLOYMENT_GUIDE.md` | 基线交接、内网部署集成与排障清单 |
| `tests/test_v3_procedural.py` & `tests/test_v2_canvas_tools.py` | v3 离线程序化图表/底图测试、v2 原子工具与自由画布 E2E 回归测试 |
| `dist/byd-poster-maker-v3.zip` | 面向内部 SkillHub 的白名单精简分发包（`< 100 MB`） |

---

## 3. 内部桌面智能体（DeerFlow 架构）体验优化准则

在修改 `SKILL.md`、`references/` 或 `scripts/` 时，优先从真实内部员工在桌面智能体里的使用体验出发：

1. **指令防幻觉与自由画布底线约束**：
   - v2 鼓励大模型在自由画布上排布高质量自包含 HTML/CSS，但必须通过 **`SKILL.md` 排版底线 + DOM 强裁判** 兜住轻量模型（如 Flash）的视觉下限：默认统一用修长 `9:16`（`1080×1920`），仅极简信息（≤3 项）自动切 `3:4` 防空洞；1080px 画布标签 ≥ 24px / 正文 ≥ 32px / 主标题 ≥ 76px；`--font-display` 仅用于主标题，日期正文必用 `--font-sans` 并加字距；严禁“顶部硬切小图 + 底部大白板”。
   - `SKILL.md` 必须精简清晰，体积严格控制在 **`< 7500 bytes`**，避免挤占宿主上下文预算；新增或调整脚本参数时必须同步更新 `SKILL.md`。
2. **工具绑定与优雅降级**：
   - 本仓库（内网发行版）固定绑定内部工具名：**`read_image`**（多模态视觉终检与查看底图速览墙）与 **`text2img-drawer`**（可选文生图增强，带水印素材一步用 `canvas_tools.py clean-image` 清理）。
   - **严禁**引入占位符（如 `{{TOOL_...}}`）或本机私有开发工具/MCP 名称（如 `seedream-5-5`、`read_file`）。
   - 当上述视觉工具未启用、报错或重试满 2 次时，流程必须无缝降级：底图回退 120 图离线池，质检以 DOM 硬检为准立即放行交付 PNG，严禁阻塞导出；**未真实调用 `read_image` 时严禁声称已做视觉检查**。
3. **跨平台与沙箱兼容（Windows 开发 ↔ Linux/Docker 容器运行）**：
   - `render_and_inspect.py` 必须默认携带容器安全启动参数（`--no-sandbox`、`--disable-dev-shm-usage`、`--disable-gpu`、`--font-render-hinting=none`），支持 `PLAYWRIGHT_CHROMIUM_PATH` 探测，并用 `try/except/finally` 保证超时返回结构化 JSON 且彻底回收浏览器进程。
   - 沙箱环境下不得假设看图工具可直接读取 Skill 安装目录；选图速览墙通过 `list-heroes --copy-sheet "<SESSION_DIR>"` 拷贝到当前工作区后再读取。
4. **交互闭环与多轮体验**：
   - 保护 5 个关键体验门禁：**极模糊输入一次性追问**、**首次出图必展「0 秒选型双墙」**（无论原本齐全还是追问补齐，必先展示 `recipes_sheet.jpg` 与 `palettes_sheet.jpg` 让用户选或确认按推荐生成；仅当用户已上传明确参考海报或自带底图并要求直接仿作/排版时，可免展双墙直出）、**事实零虚构与表达善提炼**、**`read_image` 真实视觉终检（不阻塞）**、**多轮精修不改终稿路径**（草稿用 `draft_vN.html`，终稿统一输出 `poster_final.png` 及 `poster_final_share.jpg`，避免更换文件名与宿主产物登记机制冲突）。
   - 交付说明必须对照渲染返回的真实 `pngWidth × pngHeight` 汇报画幅，杜绝误报。
5. **响应速度意识**：
   - 保持离线取色 `<30ms`、`clean-image` `<150ms`、多轮局部改 HTML 重渲 `<5s`；避免在常规路径引入冗余调用或重复生图。

---

## 4. 不可违背的业务与技术红线（Hard Rules）

1. **全集团去部门化**：严禁在默认模板、范本或生成逻辑中硬编码任何部门名或默认「BYD」抬头；机构/品牌署名必须严格来自用户输入，未提及则留空不显示。
2. **事实零虚构，表达善提炼**：时间、地点、讲师、主办方、大纲、奖品、参与要求等事实必须严格源自用户输入，严禁无中生有编造大纲板块或规则来凑字数；长文本/文档须主动提炼浓缩为短句与要点卡片（切忌大段照搬），精简输入可克制润色引导并用 `3:4` 紧凑构图兜底。
3. **二维码默认关闭**：仅当用户提供真实链接或上传二维码图片时渲染，绝不虚构假二维码或联系方式。
4. **品牌 VI 纯增量（Opt-In）**：7 大品牌官方色板与矢量 SVG Logo 默认关闭，优先使用 `color_extractor.py` 离线取色；仅在用户明确要求时开启。
5. **100% 纯内网离线**：生成的所有 HTML、文档与资源严禁包含任何 `http/https` 外链（CDN、Google Fonts、外链图片等）；`render_and_inspect.py` 外网拦截必须保持生效（精准放行 inline SVG 命名空间）。
6. **默认必配无字底图**：淘汰无配图纯白板硬排版，默认从 120 张离线无字底图池匹配（或 `text2img-drawer` 生成无文字底图），底图与内容区须自然融合。
7. **审美基调约束**：坚持明亮、通透、现代杂志编辑感、阳光建筑、陶瓷/玻璃静物、扁平插画、温润丝绸、新中式水墨风格；避免暗黑赛博风、顶部硬切小图配大片死白。
8. **字体路由逻辑冻结**：除非用户显式要求，**不要修改** `font_loader.py` 与底层字体自动选择路由规则，也不要给 `patch_poster.py` 增加 `--font` 参数。
9. **SkillHub 静态安全扫描红线**：所有运行时 `.py` 脚本严禁出现 `base64.b64encode`、`open(*_path)` 命名（如 `open(img_path)` / `open(png_path)`）与裸 `^ 0x5412`；`SKILL.md` frontmatter 必须包含 `license: Proprietary`。
10. **安全与隐私红线**：严禁将任何 API Key、Token、内网私有地址、员工域账号、未脱敏真实业务数据或员工隐私信息写入代码、文档或提交至 GitHub。

---

## 5. 开发与修改后验证规范

修改 `scripts/`、`SKILL.md`、`references/` 或 `assets/` 后，提交前必须在本地运行核心测试套件（Windows PowerShell）：

```powershell
# v2 核心原子工具、自由画布与跨平台护栏（必跑）
python tests/test_v2_canvas_tools.py
python tests/test_cross_platform_and_guardrails.py
python tests/test_step2_archetypes_and_variants.py
python tests/test_patch_multi_engine.py
python tests/run_e2e_suite.py

# 按改动范围补充回归
python tests/test_brand_vi_optin.py
python tests/test_user_media_and_qr.py
python tests/test_fonts_verified.py
```

- **核查 `SKILL.md` 规范**：确认体积 `< 7500 bytes`，含 `license: Proprietary`，无 `{{TOOL_`、无 `seedream-5-5`/`read_file`，内网工具名为 `read_image` 与 `text2img-drawer`。
- **更新成品示例图时**：若覆盖了 `examples/` 下同名 PNG，需同步递增 `examples/README.md` 中的 `?raw=true&v=N` 参数以破除 GitHub CDN 缓存。

---

## 6. SkillHub 分发包打包规范（每次推送 GitHub 同步更新）

为方便研发同学从 GitHub 拉取后直接上传至内部 **SkillHub**，每次涉及运行时文件（`SKILL.md`、`references/`、`scripts/`、`assets/`）的改动准备推送 GitHub 时，**必须同步重新生成精简版 Skill 压缩包 `dist/byd-poster-maker-v2.zip` 并一并提交推送**（仅修改 `docs/`、`tests/`、`AGENTS.md` 等非运行时文件时可按需跳过）。

1. **体积硬红线**：压缩包必须严格 **`< 100 MB`**（内部 SkillHub 上传上限 100 MB，亦满足 GitHub 单文件上限；按白名单打包实测约 **54~58 MB**）。
2. **包内目录结构**：压缩包顶层包含 `byd-poster-maker-v2/` 目录（解压即用，`byd-poster-maker-v2/SKILL.md` 位于首层）。
3. **白名单（仅保留运行时必需文件）**：
   - `SKILL.md`
   - `references/`（全部参考规范与 `brief-example.json`）
   - `scripts/` 中的运行时脚本：`canvas_tools.py`、`procedural_graphics.py`、`render_and_inspect.py`、`color_extractor.py`、`brand_vi.py`、`font_loader.py`、`make_qrcode.py`、`layout_archetypes.py`、`multi_variant.py`、`compose_blocks.py`、`patch_poster.py`、`render_template.py`
   - `assets/fonts/`、`assets/brands/`、`assets/css/`、`assets/pickers/`（`recipes_sheet.jpg` 与 `palettes_sheet.jpg`）
   - `assets/curated_heroes/manifest.json` 及 `assets/curated_heroes/01_*` ~ `08_*`（120 张离线底图 + 8 张 `heroes_sheet.jpg`）
4. **必须剔除的非运行文件**：
   - `examples/`、`template_library/`、`docs/`、`tests/`、`dist/`、`README.md`、`AGENTS.md`、`.git/`、`.gitignore`
   - 运行时临时目录：`workspace/`、`output/`、`outputs/`、`templates/`、`assets/ai_heroes/`、`assets/qrcodes/`
   - 底图质检墙与草稿：`assets/curated_heroes/00_curated_heroes_*_wall.*`、`assets/curated_heroes/remaining_27_prompts.json`
   - 维护脚本与缓存：`scripts/rebuild_*.py`、`scripts/finalize_library.py`、`scripts/inline_templates.py`、`scripts/render_library.py`、`scripts/build_hero_sheets.py`，以及所有 `__pycache__/`、`*.pyc`、`.DS_Store`、`Thumbs.db`
5. **打包后必检项**：
   - 校验 `dist/byd-poster-maker-v2.zip` 体积严格 `< 100 MB`；
   - 校验关键入口存在（`byd-poster-maker-v2/SKILL.md`、`byd-poster-maker-v2/scripts/canvas_tools.py`、`byd-poster-maker-v2/scripts/render_and_inspect.py`、`byd-poster-maker-v2/assets/curated_heroes/manifest.json`）且不含 `examples/`、`template_library/`、`outputs/`、`workspace/`、`__pycache__/`；
   - 校验包内所有 `.py` 文件 **0 命中** `open(*_path)`、`base64.b64encode`、`^ 0x5412`；
   - 在推送后的回复中一并报告压缩包路径与实际体积（MB）。

---

## 7. Git 提交流程与高频推送规范

本阶段需要反复迭代并同步至 `https://github.com/bankshotbandwidth/AI-training`（当前 v2 主分支 **`origin/exp/v2-canvas`**），请严格遵守：

1. **精确暂存（严禁盲目 `git add .` / `git add -A`）**：
   - 先运行 `git status -s` 检查变更列表，**逐文件或按明确目录路径 `git add`**（涉及运行时改动时含同步重打的 `dist/byd-poster-maker-v2.zip`）。
   - **切勿误提交**本地临时调试脚本（如 `tests/run_v2_visual_showcase.py`）、运行时目录（`workspace/`、`output/`、`outputs/`）或其他无关本地文件。
2. **Conventional Commits 提交信息**：
   - 格式：`<type>(<scope>): <简明描述>`，例如：
     - `fix(v2-canvas): harden linux renderer and bind read_image`
     - `feat(v2-canvas): add curated layout recipes and portrait cutout`
     - `docs(v2-canvas): sync AGENTS.md with v2 primary baseline`
   - 保持单次提交职责清晰，便于在内部桌面智能体实测异常时快速 `git revert` 定位。
3. **Windows 本机代理绕过（必用）**：
   - 本机全局 Git 配置了失效代理 `http://127.0.0.1:7890`，**所有远端 Git 操作（`push` / `pull` / `fetch`）必须显式清空代理参数**：
     ```powershell
     git -c http.proxy= -c https.proxy= pull --rebase origin exp/v2-canvas
     git -c http.proxy= -c https.proxy= push origin exp/v2-canvas
     ```
   - 推送完成后，核对 `git status -s` 与最新 commit hash，并在回复中明确告知用户已推送的 commit 与验证结果。
4. **问题追踪与复盘强制记录（每次修复必更新）**：
   - 每次修复问题并准备推送 GitHub 前，**必须同步更新 `docs/ISSUE_FIX_LOG.md`**，按 `ISS-001`、`ISS-002`… 递增记录：发现日期、修复时间、问题分类、现象、根因、修复方案与改动文件、验证结果、预防措施及关联 Commit，并**严格脱敏**。
   - 该文档随本次改动一并提交推送；因 `docs/` 不在 SkillHub 打包白名单内，不占用上传包体积。
5. **其他文档同步**：
   - 当架构路由、测试套件数量、部署步骤或关键护栏发生变化时，同步更新 `docs/HANDOFF.md`（及必要时的 `docs/DEPLOYMENT_GUIDE.md`），确保下一次新开会话能无缝衔接。
