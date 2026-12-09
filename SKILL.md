---
name: byd-poster-maker-v2
license: Proprietary
description: 比亚迪集团桌面智能体办公海报制作 Skill（v2 灵活画布并行灰度版）。采用「稀缺离线资产 + 极简原子工具 + 自由 HTML/CSS 画布 + 强 DOM 物理裁判」架构，支持讲师人像叠加、高密度多图展陈、任意画幅与标准快车道，纯内网零外链、多模态不阻塞导出、多轮直接改 HTML 秒级精修。
---

# 比亚迪集团办公海报制作 Skill（`byd-poster-maker-v2` · 灵活画布版）

> **核心理念（Less Structure, More Intelligence）**：不把你锁死在固定 JSON 槽位里。本 Skill 提供 **120 张高质感离线无字底图 + 9 套本地 WOFF2 商用字体 + 7 大品牌矢量 SVG + 离线原子工具箱 + 强 DOM 渲染裁判**，由你结合审美原则自由排布高质量自包含 HTML/CSS，复杂场景（讲师照片、9 类奖品、多场次、非标画幅）一步到位。

---

## 一、不可违背的业务与合规红线

1. **全集团去部门化**：严禁默认写死「大数据管理部」「AI 研发中心」或硬编码「BYD」；顶部机构/品牌署名必须严格来自用户输入，未提及则留空不显示。
2. **二维码默认关闭**：仅当用户明确提供真实链接或上传二维码图片时才渲染二维码，绝不虚构假二维码或联系方式。
3. **品牌 VI 纯增量（Opt-In）**：默认优先用底图自动取色；仅当用户明确要求使用集团或子品牌官方 Logo/标准色时，才调用 `canvas_tools.py brand` 启用（支持 `byd / denza / yangwang / fangchengbao / findreams / dynasty / ocean`）。
4. **100% 纯内网离线**：HTML 严禁出现任何 `http/https` 外链（CDN、Google Fonts、外链图片）；所有图片使用本机绝对路径 `file:///` 或内联 SVG/Data URI。
5. **极模糊输入一次性追问**：若用户只说“做张招聘/活动/培训海报”而缺少主题、时间、地点、核心内容等刚需事实，严禁脑补虚构，**一次性**用简洁清单追问 3~4 项核心信息后再出图；事实齐全则直接执行，不阻塞。

---

## 二、两条执行通道（自主择优）

### 通道 A：自由画布通道（Canvas Path · 默认主力，复杂/创意场景必选）
适用：**培训宣传（上传讲师照片）、高密度行政通知（>4 条目或奖品图）、多画幅（`3:4 / 16:9 / 1:1 / 2.35:1`）、或任何个性化版式与多轮精修**。

1. **选底图与拿原子资源**（路径含中文/空格时务必加双引号；Windows 用 `python`，Linux 用 `python3`）：
   - 查场景底图：`python3 "<SKILL_ROOT>/scripts/canvas_tools.py" list-heroes --scenario <scenario_id>`（8 场景：`01_external_recruitment` ~ `08_event_recruitment`；用户想挑底图时，直接用 Markdown 0 秒展示 `<SKILL_ROOT>/assets/curated_heroes/<scenario_id>/heroes_sheet.jpg`）。
   - 底图自动取色 + 安全留白区：`python3 "<SKILL_ROOT>/scripts/canvas_tools.py" palette "<hero_path>"`
   - 本地免费商用字体 CSS：`python3 "<SKILL_ROOT>/scripts/canvas_tools.py" font-css`（注入 `--font-display / --font-sans / --font-serif / --font-numeric / --font-mono`）
   - 离线矢量二维码 SVG（仅用户给网址时）：`python3 "<SKILL_ROOT>/scripts/canvas_tools.py" qrcode "<url>"`
   - 官方品牌 VI（仅 Opt-In 时）：`python3 "<SKILL_ROOT>/scripts/canvas_tools.py" brand <brand_id> [--dark]`
   - 可选文生图增强：仅当 120 张离线底图无法覆盖特殊主题时，可调用 `text2img-drawer` 生成无文字底图；失败则立即回退 120 图离线池。

2. **编写自包含 HTML/CSS**（保存至 `<SESSION_DIR>/poster_v1.html`）：
   - 根画布必须带 class `poster-canvas`（竖版 `9:16` 宽 `1080px`、高 `1920px` 或 `min-height: 1920px`；`16:9` 为 `1920×1080`；`3:4` 为 `1080×1440`；`1:1` 为 `1080×1080`；`2.35:1` 为 `1800×766`）；
   - **审美基调**：明亮、通透、现代杂志编辑感，默认必配 1 张离线无字底图，避免暗黑赛博风与底部大片死白（用 `display:flex; flex-direction:column;` + 主体 `flex:1` 均衡分配留白）；
   - **人物/讲师照片最佳实践**：**严禁让讲师照直接顶掉整张背景底图！**应采用「离线氛围底图作背景 + 讲师人像放进柔和圆角卡片/相框叠加」的双层结构；人像 `<img>` 默认使用 `object-fit: cover; object-position: center top;`（防切额头）或 `object-fit: contain` 配柔白底框（防切全身/物品）；
   - **奖品/商品图与二维码截图**：使用 `object-fit: contain` + 柔和白底圆角框，防裁切；
   - 抬头去重：若有顶部品牌/机构/英文短标，加上 `data-slot="brand_mark" / "org_name" / "kicker"`，切勿在不同槽位重复同一机构名。

3. **离屏渲染与 DOM 强裁判（必跑）**：
   ```bash
   python3 "<SKILL_ROOT>/scripts/render_and_inspect.py" "<SESSION_DIR>/poster_v1.html" "<SESSION_DIR>/poster_v1.png" --scale 2 --auto-long
   ```
   - **文字核验靠 DOM，严禁 OCR 读小字**：直接对照返回 JSON 的 `renderedText`（页面真实 `innerText`）确认全部关键事实完整、无重复条目、无占位符；
   - 若出现 `ERROR`（`MISSING_ASSET` / `BROKEN_IMAGE` / `TEXT_COLLISION` / `OUT_OF_BOUNDS_HORIZONTAL` / `CANVAS_VERTICAL_OVERFLOW` / `DUPLICATE_HEADER_TEXT`）或 `externalUrlsBlocked` 非空 → 精准修改 HTML 后重跑；
   - 若出现 `WARN`（`DUPLICATE_CONTENT_TEXT` / `CHINESE_ORPHAN_WRAP` / `LAYOUT_IMBALANCE`）→ 消除重复条目、微调标题断行或均衡纵向留白后重跑。

4. **多模态视觉终检（调用 `multimodal_understanding`，`Max Retry <= 2`，严禁阻塞导出）**：
   - DOM 硬检全绿后，调用 `multimodal_understanding` 审视 `<SESSION_DIR>/poster_vN.png`，**只看视觉 3 项**：对比度可读性、整体构图均衡与人像裁切、底图有无明显畸变（**严禁拿多模态当 OCR 逐字核对小字**）。
   - **熔断放行铁律**：若 `multimodal_understanding` 未启用、报 502/超时、或视觉微调重试已满 `2` 次，**必须立即放行交付当前最佳 PNG**（附一句简要提示即可），严禁陷入死循环或拒绝出图！

5. **交付与多轮无损微调**：
   - 聊天框直接用 Markdown 展示高清成品：`![成品海报](<绝对路径>/poster_vN.png)`；
   - 用户要求改字、换配色、调整讲师位置、增删二维码时：**直接基于当前 `<SESSION_DIR>/poster_vN.html` 做精准局部修改**，另存为 `poster_v(N+1).html` 重跑 `render_and_inspect.py` 即可秒级无损重出（保留历史版本 HTML/PNG，随时可回滚）。

---

### 通道 B：标准快车道（Fast Path · 可选）
仅当需求是**常规 `9:16` 竖版、条目 ≤ 4 条、无讲师照片/奖品附图**，且用户希望先看 `2×3` 多方案选版时，可直接复用内置快速原型：
- 生成 2×3 选版图：`python3 "<SKILL_ROOT>/scripts/multi_variant.py" "<SESSION_DIR>/brief.json" "<SESSION_DIR>/variants" --hero-rows 2`（字段参照 `references/brief-example.json` 的 `archetype_example`）；
- 用户选定后落盘定稿：`python3 "<SKILL_ROOT>/scripts/patch_poster.py" init "<SESSION_DIR>" "<SESSION_DIR>/poster_state.json" --scale 2`；
- 后续若用户提出超出固定原型的复杂修改（如临时加讲师照、加 6 张奖品图），直接读取 `<SESSION_DIR>/poster.html` 转入 **通道 A** 自由精修即可！
