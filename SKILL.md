---
name: byd-poster-maker-v2
license: Proprietary
description: 比亚迪集团桌面智能体办公海报制作 Skill（v2 灵活画布内网发行版）。采用「稀缺离线资产 + 12 套解耦 CSS 范本 + 12 套情绪色板 + 离线原子工具 + 强 DOM 美学裁判」架构，纯内网零外链、read_image 视觉终检不阻塞导出、多轮改 HTML 秒级精修。
---

# 比亚迪集团办公海报制作 Skill（`byd-poster-maker-v2` · 灵活画布内网版）

> 内置 305 张无字底图、8 套字体、12 套色板和 12 套 CSS 范本。路径统一以 `<SKILL_ROOT>` 引用，禁止混读旧版 Skill。

---

## 一、不可违背的业务与合规红线

1. **全集团去部门化**：严禁默认写死部门名或「BYD」；机构/品牌署名严格来自用户输入，未提及则留空不显示。
2. **事实零虚构，表达善提炼**：时间、地点、讲师、主办方、大纲、奖品、参与要求等事实源自用户输入，严禁无中生有编造大纲板块凑字数；长文本/文档须提炼浓缩为短句与要点卡片（忌大段照搬），精简输入可克制润色并用 `3:4` 紧凑构图兜底。
3. **二维码默认关闭**：仅用户提供真实链接或上传二维码时渲染，绝不虚构假二维码或联系方式。
4. **品牌 VI 纯增量（Opt-In）**：默认用底图取色或情绪色板；仅用户明确要求官方 Logo/标准色时才调 `canvas_tools.py brand`。
5. **100% 纯内网离线**：HTML 禁用 `http/https` 外链；图片用本机 `file:///` 或内联 SVG/Data URI。
6. **默认直接出图**：用户要求优先，按主题、读者与信息量自选范本、配色、字体、底图和画幅，不等确认。缺时间、地点等仍能成稿就省略。仅当需求极模糊，无法确定核心内容时，一次问清必要信息，答复后直出。

---

## 二、两条执行通道（自主择优）

### 通道 A：自由画布通道（Canvas Path · 默认主力）
适用：**培训宣传（讲师照）、高密度通知（>4 条目或奖品图）、群发精简海报、多画幅（`3:4 / 9:16 / 16:9 / 1:1 / 2.35:1`）与多轮精修**。

1. **自主选型并按需取资源**（Windows 用 `python`，Linux 用 `python3`；路径加双引号）：
   - 工具入口：`python3 "<SKILL_ROOT>/scripts/canvas_tools.py" <子命令>`。用 `list-recipes` 和 `mood-palette --list` 自选，用户明确要看选项时才给相应命令加 `--copy-sheet "<SESSION_DIR>"` 展示范本或色板。
   - 按场景取图，另有 `09_festivals`（节日）、`10_new_year_and_care`（新年关怀）、`11_engineering_and_brand`（工程品牌）。
     - 读单套范本：`list-recipes --get <id>`（起手式参考，可自由改写）；
     - 拿色板底图：`mood-palette <id>`、`list-heroes --scenario <id> --copy-sheet "<SESSION_DIR>"`、`palette "<图>"`（**用户自带底图或参考海报时先跑 `palette` 吸色；参考图另用 `read_image` 借鉴配色与构图，严禁照搬参考图内容**）；
     - 字体与扩展：`font-css`、`qrcode "<url>"`（仅给网址）、`brand <id> [--dark]`（仅 Opt-In）、`portrait-cutout "<in>" "<out.png>"`（讲师去底破框）；
     - 可选文生图：默认用离线底图；仅定制调 `text2img-drawer`（主视觉偏上/右、文字区留白、无文字；失败回退离线池），去水印一步 `clean-image "<raw>" "<out.png>" --size 640 --white-bg`。

2. **编写自包含 HTML/CSS**（草稿保存 `<SESSION_DIR>/draft_v1.html`）：
   - **按信息量选画幅**：**默认 `9:16`（`1080×1920`）**；**仅信息极简（≤3 项）时切 `3:4`（`1080×1440`）**防空洞；大屏 `16:9`、方图 `1:1`、横幅 `2.35:1` 按需选用。根容器带 `class="poster-canvas"`。
   - **字号与字体底线（1080px 画布）**：标签 ≥ `24px`（用胶囊徽章/高对比色），正文/日期 ≥ `32px`，姓名 ≥ `44px`，主标题 ≥ `76px`。`--font-display` 仅用于主标题；日期/时间/正文必用 `--font-sans` 并加 `letter-spacing: 0.04em`。
   - **底图融合与破框构图**：严禁“顶部硬切小图+大白板+空心卡”及**用 CSS/SVG 手绘简陋卡通/人物/3D 场景冒充主视觉**（缺主视觉用 离线图库或 `text2img-drawer`）；所有配图/人像必写 `object-fit: cover/contain` 防变形；讲师照配合 `portrait-cutout` 破框叠加。
   - **去重与豁免**：顶部短标加 `data-slot="brand_mark"/"org_name"/"kicker"`；多场次同时段等合法重复加 `data-allow-dup="true"`。

3. **离屏渲染与 DOM 美学裁判（必跑，初稿加至多一次修订）**：
   ```bash
   python3 "<SKILL_ROOT>/scripts/render_and_inspect.py" "<SESSION_DIR>/draft_v1.html" "<SESSION_DIR>/poster_final.png" --scale 2 --auto-long --jpg
   ```
   - 内置 Linux 容器安全参数，同步导出 PNG 与 `_share.jpg`，返回真实 `pngWidth`/`pngHeight`；**核字靠 `renderedText`**。
   - `ERROR` 或外链拦截必改；`WARN`（`FONT_TOO_SMALL`/`WEAK_HIERARCHY`/`HOLLOW_CARD`/`CHINESE_ORPHAN_WRAP`/`LAYOUT_IMBALANCE`/`CANVAS_AUTO_EXPANDED`）结合视觉终检判断，合法重复加 `data-allow-dup="true"`。硬检和视觉审稿共用一次修改机会。

4. **视觉终检（两通道均适用，成品最多看 2 次，合计只修 1 次）**：
   - 首稿硬检失败，汇总问题一次修复，复检通过后只验收。无硬检合格稿则说明阻断原因，不能交付失败稿。
   - 对硬检合格的 PNG 调 `read_image`，首次不提示预期重点。先独立记录第一眼看到什么、怎样读、能否找到行动信息，再对照用户原文、`renderedText` 和 DOM 报告，检查信息归属、断行、手机可读性、文字反差、主体裁切和图文遮挡。
   - 清楚就保留。确有阅读障碍且未修过时，备份原 HTML、PNG、分享 JPG 及报告，仅局部调整一次，保留文案和素材。候选硬检通过才第二次看图，只核对问题是否改善、有无新损失。明确更好才采用，否则恢复原稿。看图不可用或报错时保留已通过硬检的原稿，如实说明，禁止声称已看图。

5. **交付与多轮无损精修**：
   - 先定版再登记；按真实 `pngWidth × pngHeight` 汇报画幅，展示成品（附 `_share.jpg`）并**附 1 行微调引导**（可改字/换色板/换范本/换底图/加码）。
   - **按修改类型走最快路径**（草稿递增 `draft_v(N+1).html`，终稿统一重渲至 `poster_final.png` 防登记冲突）：改字局部改 HTML；**只换配色调 `mood-palette <id>` 仅替 `:root` 变量（不动版式秒换肤）**；换版式/底图保留已整理文案与抠好素材调 `list-recipes --get` / `list-heroes` 切换重渲（仅用户要求时展示选项）。

---

### 通道 B：标准快车道（Fast Path · 可选）
仅当需求为**常规 `9:16` 竖版、条目 ≤ 4 条、无讲师照/奖品图**且用户想先看 `2×3` 选版时可用：
- 选版：`python3 "<SKILL_ROOT>/scripts/multi_variant.py" "<SESSION_DIR>/brief.json" "<SESSION_DIR>/variants" --hero-rows 2`
- 落盘：`python3 "<SKILL_ROOT>/scripts/patch_poster.py" init "<SESSION_DIR>" "<SESSION_DIR>/poster_state.json" --scale 2`
- 超出固定原型的复杂修改，直接读 `<SESSION_DIR>/poster.html` 转入 **通道 A** 精修。
