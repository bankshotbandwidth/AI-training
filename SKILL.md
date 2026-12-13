---
name: byd-poster-maker-v2
license: Proprietary
description: 比亚迪集团桌面智能体办公海报制作 Skill（v2 灵活画布内网发行版）。采用「稀缺离线资产 + 极简原子工具 + 自由 HTML/CSS 画布 + 强 DOM 物理裁判」架构，支持讲师人像叠加、高密度多图展陈、任意画幅与标准快车道，纯内网零外链、read_image 视觉终检不阻塞导出、多轮直接改 HTML 秒级精修。
---

# 比亚迪集团办公海报制作 Skill（`byd-poster-maker-v2` · 灵活画布内网版）

> **核心理念（Less Structure, More Intelligence）**：提供 **120 张离线无字底图 + 9 套本地 WOFF2 字体 + 7 大品牌矢量 SVG + 离线原子工具 + 强 DOM 裁判**，由你结合排版底线自由编写自包含 HTML/CSS。路径统一以 `<SKILL_ROOT>` 引用，禁止混读旧版 Skill。

---

## 一、不可违背的业务与合规红线

1. **全集团去部门化**：严禁默认写死部门名或「BYD」；机构/品牌署名严格来自用户输入，未提及则留空不显示。
2. **事实零虚构，表达善提炼**：时间、地点、讲师、主办方、大纲、奖品、参与要求等事实源自用户输入，严禁无中生有编造大纲板块凑字数；长文本/文档须提炼浓缩为短句与要点卡片（忌大段照搬），精简输入可克制润色并用 `3:4` 紧凑构图兜底。
3. **二维码默认关闭**：仅用户提供真实链接或上传二维码时渲染，绝不虚构假二维码或联系方式。
4. **品牌 VI 纯增量（Opt-In）**：默认用底图取色；仅用户明确要求官方 Logo/标准色时才调 `canvas_tools.py brand`。
5. **100% 纯内网离线**：HTML 禁用 `http/https` 外链；图片用本机 `file:///` 或内联 SVG/Data URI。
6. **极模糊输入一次性追问**：缺主题、时间、地点等刚需事实时，一次性追问 3~4 项后再出图；事实齐全直接执行。

---

## 二、两条执行通道（自主择优）

### 通道 A：自由画布通道（Canvas Path · 默认主力）
适用：**培训宣传（讲师照）、高密度通知（>4 条目或奖品图）、群发精简海报、多画幅（`3:4 / 9:16 / 16:9 / 1:1 / 2.35:1`）与多轮精修**。

1. **选底图与拿原子资源**（Windows 用 `python`，Linux 用 `python3`；路径含中文/空格加双引号）：
   - 查底图并拷贝速览拼图到工作区（解决沙箱权限）：
     `python3 "<SKILL_ROOT>/scripts/canvas_tools.py" list-heroes --scenario <scenario_id> --copy-sheet "<SESSION_DIR>"`（`01_external_recruitment` ~ `08_event_recruitment`；用 `read_image` 看返回的 `sheet_path` 选图）。
   - 底图取色与留白区：`python3 "<SKILL_ROOT>/scripts/canvas_tools.py" palette "<hero_path>"`（含 `accent` 与高饱和 `badge_accent`）。
   - 本地商用字体 CSS：`python3 "<SKILL_ROOT>/scripts/canvas_tools.py" font-css`
   - 离线矢量二维码 SVG（仅用户给网址时）：`python3 "<SKILL_ROOT>/scripts/canvas_tools.py" qrcode "<url>"`
   - 官方品牌 VI（仅 Opt-In 时）：`python3 "<SKILL_ROOT>/scripts/canvas_tools.py" brand <brand_id> [--dark]`
   - 可选文生图与去水印：需定制奖品图/特殊底图时调 `text2img-drawer`；若带水印或灰底，**一步调用**离线清理（禁手写多轮擦水印脚本）：
     `python3 "<SKILL_ROOT>/scripts/canvas_tools.py" clean-image "<raw_img>" "<SESSION_DIR>/assets/<name>.png" --size 640 --white-bg`

2. **编写自包含 HTML/CSS**（草稿保存 `<SESSION_DIR>/draft_v1.html`）：
   - **按信息量选画幅**：精简信息（≤3 项，如主题+讲师+时间）或微信群发海报，**默认优先 `3:4`（`1080×1440`）**；内容丰富选 `9:16`（`1080×1920`）；横版选 `16:9`（`1920×1080`）。根容器必须带 `class="poster-canvas"`。
   - **字号与字体防挤底线（1080px 画布）**：辅助标签 ≥ `24px`（配胶囊徽章或高对比色，禁用淡灰小字）；正文/日期 ≥ `32px`；讲师姓名/核心数字 ≥ `44px`；主标题 ≥ `76px`。`--font-display`（得意黑）**仅用于大号主标题**；日期、时间、地点、人名、正文**必须用 `--font-sans`（思源黑体）** 并加 `letter-spacing: 0.03em~0.05em`，严禁用窄斜体排日期导致字符粘连。
   - **底图融合与构图基调**：明亮、通透、现代杂志编辑感。严禁“顶部硬切圆角小图 + 底部大白板 + 宽大空心白卡片”的割裂拼贴；应采用**满版底图 + 柔光渐变遮罩**，或**顶部大图占 45%~55% + 底部羽化渐变过渡**；卡片宽度随内容紧凑排版，用 `display:flex; flex-direction:column;` + 主体 `flex:1` 均衡留白。
   - **人像与奖品图**：严禁让讲师照顶掉背景底图；用「氛围底图 + 讲师圆角卡片」双层叠加，人像用 `object-fit: cover; object-position: center top;`（防切额头）；奖品/二维码用 `object-fit: contain` + 柔白底圆角框。
   - **抬头去重与合法重复豁免**：顶部品牌/机构/英文短标加 `data-slot="brand_mark" / "org_name" / "kicker"`；多场次同一时段等合法重复事实加 `data-allow-dup="true"` 豁免误报。

3. **离屏渲染与 DOM 强裁判（必跑）**：
   ```bash
   python3 "<SKILL_ROOT>/scripts/render_and_inspect.py" "<SESSION_DIR>/draft_v1.html" "<SESSION_DIR>/poster_final.png" --scale 2 --auto-long --jpg
   ```
   - 脚本默认内置 Linux 容器安全启动参数（`--no-sandbox` / `--disable-dev-shm-usage`），同步输出高清 `poster_final.png` 与群发轻量版 `poster_final_share.jpg`，并在 JSON 返回真实 `pngWidth` / `pngHeight`。
   - **核字靠 DOM `renderedText`**，严禁 OCR 读小字；
   - `ERROR` 或 `externalUrlsBlocked` 非空 → 必改 HTML 重跑；
   - `WARN` 分类处理：`FONT_TOO_SMALL` / `CHINESE_ORPHAN_WRAP` / `LAYOUT_IMBALANCE` / `CANVAS_AUTO_EXPANDED` 优先优化排版；`DUPLICATE_CONTENT_TEXT` 若属真实业务事实（如两场次同时段），加 `data-allow-dup="true"` 即可，严禁为消 WARN 篡改事实。

4. **多模态视觉终检（强制调用 `read_image`，`Max Retry <= 2`，绝不阻塞）**：
   - DOM 通过后，调 `read_image` 审 `<SESSION_DIR>/poster_final.png`，只看 3 项：对比度与字号可读性、构图均衡与人像裁切、底图畸变或压字。**未调用 `read_image` 严禁声称已视觉检查**。
   - **熔断放行**：`read_image` 不可用/报错或重试满 `2` 次时，**立即放行交付当前最佳成品**，严禁死循环。

5. **交付与多轮精修**：
   - 先定版再登记产物；按 JSON 真实 `pngWidth × pngHeight` 汇报画幅，Markdown 展示成品（群发可附 `_share.jpg`）。
   - 多轮修改基于 `draft_vN.html` 另存 `draft_v(N+1).html`，重渲输出至 `poster_final.png`（保留历史 HTML 随时回滚，不改终稿路径防宿主登记冲突）。

---

### 通道 B：标准快车道（Fast Path · 可选）
仅当需求为**常规 `9:16` 竖版、条目 ≤ 4 条、无讲师照/奖品图**且用户想先看 `2×3` 选版时可用：
- 选版：`python3 "<SKILL_ROOT>/scripts/multi_variant.py" "<SESSION_DIR>/brief.json" "<SESSION_DIR>/variants" --hero-rows 2`
- 落盘：`python3 "<SKILL_ROOT>/scripts/patch_poster.py" init "<SESSION_DIR>" "<SESSION_DIR>/poster_state.json" --scale 2`
- 超出固定原型的复杂修改，直接读 `<SESSION_DIR>/poster.html` 转入 **通道 A** 精修。
