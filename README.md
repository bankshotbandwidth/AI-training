# Enterprise Poster Maker Skill（企业级办公海报制作 Skill）

## v4.0.0-rc.3 · 同一个排版，换一张图

[GitHub 预发布](https://github.com/bankshotbandwidth/AI-training/releases/tag/v4.0.0-rc.3) · [下载本版安装包](https://github.com/bankshotbandwidth/AI-training/releases/download/v4.0.0-rc.3/byd-poster-maker-v4-candidate.zip) · [效果与实测](docs/ART_LIBRARY.md) · [如何挑图和恢复](references/art.md)

同事可以直接说“图片换成团队讨论，文字和报名码保留”，也能先拿到一张对照图，选中编号后再出高清稿。每行用同一款海报，左边是模板原图，右边是两种替代方案。

![内招、篮球和中秋的原图与备选](docs/art-comparison.jpg)

## 当前主线 · 成品模板和动态主视觉

[安装候选包](dist/byd-poster-maker-v4-candidate.zip) · [员工原话全流程实测](docs/EMPLOYEE_1017.md) · [设计判断与实测](docs/SCENE_DESIGN.md) · [场景选款](references/classics.md) · [内招、讲师和奖品](references/office.md)

入口沿用 `byd-poster-maker-v3`。新增内容已经集成进同一套海报 Skill。模型从原话中提取事实，选成品款并生成业务 JSON。内置图片、用户图片和经过确认的无字主图都由本地排版程序加字。需要改时间、电话或某张图片时，从上次发布的状态开始。

![内招的三种摄影和三种杂志版](assets/editions/internal/editions.jpg)

## 历史候选和兼容工具

> **[v4.0.0-rc.2 · V4 第九轮候选](https://github.com/bankshotbandwidth/AI-training/releases/tag/v4.0.0-rc.2)**　[受控排版、验收记录与限制](docs/V4_DS_ROUND9.md) · [第八轮历史实测](docs/V4_DS_ROUND8.md) · [隔离试用包](https://github.com/bankshotbandwidth/AI-training/releases/download/v4.0.0-rc.2/byd-poster-maker-v4-candidate.zip)。常规单稿由程序按素材、内容和画幅选择固定范本或模块，定制需求保留自由画布。对外只使用本次回执中的中文命名稿。沿用 v3 安装名，生产环境待验收。

## 主线开发与历史版本

统一在 `main` 集成，按附注 Tag 和 GitHub Release 发布。[版本索引与校验值](CHANGELOG.md) · [全部 Release](https://github.com/bankshotbandwidth/AI-training/releases) · [发布规则](AGENTS.md#7-版本管理与每次发布必做项)。请下载 Release 的 Skill ZIP，勿安装自动生成的源码压缩包。

基于 `exp/v3-procedural@f940741`，当前已接通阿里云 DeepSeek V4.1 Flash 1017。T01 已接入自由画布的来源核对和通道 B 的议程检查。T02 已接入四类图表的数值和项目核对。可离线运行 `python tests/test_v4_canvas_facts.py`、`python tests/test_v4_agenda.py` 和 `python tests/test_v4_charts.py`。已在研发宿主完成 1017 四场景实调与定向复测，批次结果见交接文档。内网环境和稳定性仍待验收。dist 只保留最新候选包，旧版可从版本索引追溯。

1. [交接进度与首次运行](docs/HANDOFF.md) · [1017 调用与排错](docs/DEEPSEEK_1017_TESTING.md)
2. [v3 架构与视觉诊断](docs/V3_ARCHITECTURE_VISUAL_REVIEW.html)（拉取后用浏览器打开，图片已内嵌）
3. [v4 改造落地方案与验收标准](docs/V4_IMPLEMENTATION_PLAN.md)

在仓库根目录运行 `python tests/setup_v4.py` 安装开发依赖并执行离线验证。需要 Python 3.10+。下文保留 v3 使用与部署资料。

> **新手同事与部署同学推荐先看**：
> - **内部部署与集成清单（上线要改哪几处）**：[docs/DEPLOYMENT_GUIDE.md](docs/DEPLOYMENT_GUIDE.md)
> - **在线通俗图文讲解版（含 Mermaid 全流程图）**：[docs/SKILL_GUIDE.md](docs/SKILL_GUIDE.md)
> - **离线交互式网页讲解版（浏览器双击即看，纯内网可用）**：[docs/SKILL_GUIDE.html](docs/SKILL_GUIDE.html)

面向企业内部桌面智能体打造的**纯内网离线办公海报制作 Skill**，采用 **「一套共享底座 + 可插拔双视觉内核」** 架构：
- **内核 A（纯前端平面构成引擎）**：融合业界顶尖前端/画布设计 Skill 思路，内置 4 款免费商用离线展示字体、5 大办公画幅与 10 大乐高信息积木，零外部生图依赖、秒级出图；
- **内核 B（防御型生图视觉包）**：内置 **8 大场景 × 15 种设计师级风格 = 120 张**无字无水印离线精选底图（以浅色明亮、建筑实景、扁平插画、丝绸陶瓷等现代高质感为主，含每场景 15 图编号速览墙），通过 6 大构图原型与防御式视窗挂载，并支持可选实时生图与自动熔断降级。

---

## 核心特性
- **7 大构图引擎（6 大高阶原型 + 乐高积木）+ 3 方案自动择优**：彻底打破单一“顶图+卡片+黑底栏”模板感，内置整版出血压字（自动检测底图安全留白区）、杂志编辑风、新中式竖排印章、巨型数字、斜切动感、居中仪式感画框 6 大高阶原型 + 经典乐高积木流，支持一键生成 3 套截然不同方案供用户或 VLM 择优。
- **离线底图自动取色（WCAG AA 保障）**：内置 `scripts/color_extractor.py`（`< 30ms`），自动从任意底图提取主色推导协调主题色板，告别图文配色割裂。
- **中台通用去部门化**：严禁写死任何开发部门署名；顶部品牌标、部门名称、二维码均为 100% 动态可选槽位（无链接/图片时自动隐藏二维码，切换无码通栏落款）。
- **全办公 5 大画幅矩阵**：原生支持 `9:16`（手机海报/长图）、`3:4`（社群卡片）、`16:9`（4K 会议室大屏欢迎页）、`1:1`（方图通知）、`2.35:1`（微信公众号头图）。
- **10 大乐高信息积木**：自由组合 `masthead`、`hero`、`kpi_wall`、`guest_wall`、`timeline`、`comparison`、`process_steps`、`quote_callout`、`svg_bar_chart`（纯代码矢量柱状图）、`footer`。
- **纯内网零依赖离线渲染 + 5 维硬检**：自动调用本机 Edge/Chrome 离屏 `@2x` 渲染，拦截一切外网请求，自动检测破图、溢出（支持 `--auto-long` 自动拉长）、碰撞与**中文标题末行单字寡行折行**。
- **多轮无损微调状态机**：基于 `poster_state.json` 支持锁底图改字、换色、增删二维码与版本回滚（`< 2s` 重出）。

---

## 目录结构
```text
├── SKILL.md                         # 核心 Agent Skill 指令（已绑定 multimodal_understanding 与 text2img-drawer）
├── docs/ARCHITECTURE_DESIGN.md      # 完整技术架构与开发指导文档
├── references/
│   ├── pure-frontend-craft.md       # 纯前端平面海报权威设计法则与 Anti-Slop 黑名单
│   ├── copywriting-rules.md         # 8 大场景海报级短文案提炼规范
│   ├── lego-blocks-spec.md          # 5 大画幅、10 大乐高积木与参考图风格迁移规范
│   └── hybrid-ai-visual-spec.md     # Phase 2 防御式 AI 视窗与熔断降级规范
├── scripts/
│   ├── render_template.py           # 8 大场景参数化自包含 HTML 模板引擎
│   ├── compose_blocks.py            # 5 画幅 × 10 积木乐高拼装与 AI 视窗挂载引擎
│   ├── layout_archetypes.py         # 6 大高阶构图原型引擎（整版出血压字/杂志/竖排/巨型数字等）
│   ├── multi_variant.py             # 单需求一键生成 3 套构图方案 + 三选一择优对比卡
│   ├── color_extractor.py           # 离线底图自动取色（WCAG AA）+ 显著性文字安全区检测
│   ├── patch_poster.py              # 会话状态持久化与多轮增量 Patch / 回滚引擎
│   ├── render_and_inspect.py        # 本机 Edge/Chrome 离线 @2x 渲染 + 5 维硬检引擎
│   ├── make_qrcode.py               # 零外部依赖纯 Python 离线矢量 SVG 二维码生成器
│   └── font_loader.py               # 本地免费商用展示字体自动扫描挂载器
├── assets/
│   ├── fonts/                       # 内置 4 款 SIL OFL 1.1 免费商用离线展示字体
│   ├── curated_heroes/              # 120 张（8 场景 × 15 风格）离线精选无字底图 + manifest.json + 8 场景速览墙
│   └── css/poster-craft.css         # 平面质感基础样式参考
├── template_library/                # 8 大场景 × 16 套自包含示范模板、预览图与选版 picker.png
└── tests/                           # 单元测试、Phase 1.5/2 测试、端到端套件与 50 条黄金评测集
```

---

## 快速集成到桌面智能体
1. **视觉工具开箱即用**：[SKILL.md](SKILL.md) 已直接绑定内部视觉工具：
   - `multimodal_understanding`：多模态视觉质检与方案择优；
   - `text2img-drawer`：文生图工具（可选增强，仅当 120 张离线底图无法覆盖特殊主题时调用）。
2. **本地运行环境要求**：Python 3.10+、`playwright`（无需下载 Chromium，自动复用员工本机自带的 Microsoft Edge / Google Chrome）。
3. **一键运行自动化测试**：
   ```powershell
   python tests/test_step1_renderer.py
   python tests/test_step2_template_engine.py
   python tests/test_step3_patch_engine.py
   python tests/test_phase1_5_upgrades.py
   python tests/test_phase2_visual_pack.py
   python tests/run_e2e_suite.py
   ```
