---
name: byd-poster-maker-v3
license: Proprietary
description: 比亚迪集团桌面智能体办公海报制作 Skill（v3 离线程序化视觉版）。基于灵活画布、强 DOM 美学裁判与纯 Python 离线精确图表（donut/bar/kpi/radar）+ 程序化影棚底图渲染，纯内网零外链、read_image 视觉终检不阻塞导出。
---

# 比亚迪集团办公海报制作 Skill（`byd-poster-maker-v3` · 灵活画布 + 离线程序化视觉版）

> **核心理念**：**120 张离线无字底图 + 8 套 WOFF2 字体 + 12 套情绪色板 + 12 套解耦范本 + 离线程序化图表/底图渲染器 + 强 DOM 裁判**。路径统一用 `<SKILL_ROOT>`，禁混读旧版。

---

## 一、不可违背的业务与合规红线

1. **全集团去部门化**：严禁默认写死部门名或「BYD」；机构/品牌署名严格来自用户输入，未提及则留空不显示。
2. **事实零虚构，表达善提炼**：时间、地点、讲师、主办方、大纲、奖品、规则均须源自用户输入，严禁编造凑字数；长文/文档提炼为短句卡片，精简输入可用 `3:4` 紧凑构图兜底。
3. **二维码默认关闭**：仅用户提供真实链接或上传二维码时渲染，绝不虚构假二维码或联系方式。
4. **品牌 VI 纯增量（Opt-In）**：默认用底图取色或情绪色板；仅用户明确要求官方 Logo/标准色时才调 `canvas_tools.py brand`。
5. **100% 纯内网离线**：HTML 禁用 `http/https` 外链；图片用本机 `file:///` 或内联 SVG/Data URI。
6. **先问清再选型，首次必展双墙**：缺主题、时间、地点等刚需事实时，先一次性追问 3~4 项；**首次出图前必先展双墙并给推荐，待用户确认后再出图**（仅用户已上传底图或参考海报并要求直接排版/仿作，或多轮精修时免展）。

---

## 二、两条执行通道（自主择优）

### 通道 A：自由画布通道（Canvas Path · 默认主力）
适用：**培训宣传（讲师照）、高密度通知（>4 条目或奖品图）、群发精简海报、多画幅（`3:4 / 9:16 / 16:9 / 1:1 / 2.35:1`）与多轮精修**。

1. **首次必走「0 秒选型双墙」与拿原子资源**（Windows 用 `python`，Linux 用 `python3`；路径加双引号）：
   - **Step 1a（首次必跑 · 展双墙选型）**：
     `python3 "<SKILL_ROOT>/scripts/canvas_tools.py" list-recipes --copy-sheet "<SESSION_DIR>"`
     `python3 "<SKILL_ROOT>/scripts/canvas_tools.py" mood-palette --list --copy-sheet "<SESSION_DIR>"`
     Markdown 展示 `recipes_sheet.jpg` 与 `palettes_sheet.jpg` 并推荐 1–2 组编号，**等用户选定或确认按推荐后再继续**。
   - **Step 1b（确认后按需取资源）**：
     - 读单套范本：`list-recipes --get <id>`（起手式参考，可自由改写）；
     - 拿色板底图：`mood-palette <id>`、`list-heroes --scenario <id> --copy-sheet "<SESSION_DIR>"`、`palette "<图>"`（**用户自带底图或参考海报时先跑 `palette` 吸色；参考图另用 `read_image` 借鉴配色与构图，严禁照搬参考图内容**）；
     - 字体与扩展：`font-css`、`qrcode "<url>"`（仅给网址）、`brand <id> [--dark]`（仅 Opt-In）、`portrait-cutout "<in>" "<out.png>"`（讲师去底破框）；
     - 离线程序化视觉（v3）：有占比/对比/KPI/雷达数据时调 `chart --type donut|bar|kpi|radar --data '<JSON>' --mood <id>`（严禁手写 SVG 图表）；按色板定制无字抽象底图调 `gen-hero "<out.png>" --style aurora_silk|glass_prism|ink_wash|topo_grid|festive_bokeh --mood <id> --aspect <ratio>`；
     - 可选文生图：默认用 120 张离线底图或 `gen-hero`；仅需具象定制画面调 `text2img-drawer`（主视觉偏上/右、无文字；失败回退），去水印用 `clean-image "<raw>" "<out.png>" --size 640 --white-bg`。

2. **编写自包含 HTML/CSS**（草稿保存 `<SESSION_DIR>/draft_v1.html`）：
   - **按信息量选画幅**：**默认 `9:16`（`1080×1920`）**；**仅信息极简（≤3 项）时切 `3:4`（`1080×1440`）**防空洞；大屏 `16:9`、方图 `1:1`、横幅 `2.35:1` 按需选用。根容器带 `class="poster-canvas"`。
   - **字号与字体底线（1080px 画布）**：标签 ≥ `24px`（用胶囊徽章/高对比色），正文/日期 ≥ `32px`，姓名 ≥ `44px`，主标题 ≥ `76px`。`--font-display` 仅用于主标题；日期/时间/正文必用 `--font-sans` 并加 `letter-spacing: 0.04em`。
   - **底图融合与破框构图**：严禁“顶部硬切小图+大白板+空心卡”及**用 CSS/SVG 手绘简陋卡通/人物/3D 场景冒充主视觉**（缺主视觉用 120 图库或 `text2img-drawer`）；所有配图/人像必写 `object-fit: cover/contain` 防变形；讲师照配合 `portrait-cutout` 破框叠加。
   - **去重与豁免**：顶部短标加 `data-slot="brand_mark"/"org_name"/"kicker"`；多场次同时段等合法重复加 `data-allow-dup="true"`。

3. **离屏渲染与 DOM 美学裁判（必跑，首版总渲染硬上限 ≤ 3 次）**：
   ```bash
   python3 "<SKILL_ROOT>/scripts/render_and_inspect.py" "<SESSION_DIR>/draft_v1.html" "<SESSION_DIR>/poster_final.png" --scale 2 --auto-long --jpg
   ```
   - 内置 Linux 容器安全参数，同步导出 PNG 与 `_share.jpg`，返回真实 `pngWidth`/`pngHeight`；**核字靠 `renderedText`**。
   - `ERROR` 或外链拦截必改；`WARN`（`FONT_TOO_SMALL`/`WEAK_HIERARCHY`/`HOLLOW_CARD`/`CHINESE_ORPHAN_WRAP`/`LAYOUT_IMBALANCE`/`CANVAS_AUTO_EXPANDED`）优先修一次，合法重复加 `data-allow-dup="true"`。**首版未交付前最多渲染 3 次，严禁出现 `draft_v4` 及以上**。

4. **多模态视觉终检（`read_image` 审成品硬上限 ≤ 2 次，绝不自嗨改七八版）**：
   - 第 1 次调 `read_image` 审 `<SESSION_DIR>/poster_final.png`，过 5 问：① 主标题是第一眼焦点？② 底图无硬切？③ 无空心大白框且人像无裁切变形？④ 日期不粘连？⑤ 像海报非 Word？
   - 仅存在硬伤时**一次性合并修完**重渲并调第 2 次 `read_image`；**无论第 2 次结果如何或工具报错，必须立即交付！严禁调第 3 次**（未调用严禁声称已检）。

5. **交付与多轮无损精修**：
   - 先定版再登记；按真实 `pngWidth × pngHeight` 汇报画幅，展示成品（附 `_share.jpg`）并**附 1 行微调引导**（可改字/换色板/换范本/换底图/加码）。
   - **按修改类型走最快路径**（草稿递增 `draft_v(N+1).html`，终稿统一重渲至 `poster_final.png` 防登记冲突）：改字局部改 HTML；**只换配色调 `mood-palette <id>` 仅替 `:root` 变量（不动版式秒换肤）**；换版式/底图保留已整理文案与抠好素材调 `list-recipes --get` / `list-heroes` 切换重渲（重挑时可再展双墙）。

---

### 通道 B：标准快车道（Fast Path · 可选）
仅当需求为**常规 `9:16` 竖版、条目 ≤ 4 条、无讲师照/奖品图**且用户想先看 `2×3` 选版时可用：
- 选版：`python3 "<SKILL_ROOT>/scripts/multi_variant.py" "<SESSION_DIR>/brief.json" "<SESSION_DIR>/variants" --hero-rows 2`
- 落盘：`python3 "<SKILL_ROOT>/scripts/patch_poster.py" init "<SESSION_DIR>" "<SESSION_DIR>/poster_state.json" --scale 2`
- 超出固定原型的复杂修改，直接读 `<SESSION_DIR>/poster.html` 转入 **通道 A** 精修。
