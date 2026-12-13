---
name: byd-poster-maker-v2
license: Proprietary
description: 比亚迪集团桌面智能体办公海报制作 Skill（v2 灵活画布内网发行版）。采用「稀缺离线资产 + 12 套解耦 CSS 范本 + 12 套情绪色板 + 离线原子工具 + 强 DOM 美学裁判」架构，纯内网零外链、read_image 视觉终检不阻塞导出、多轮改 HTML 秒级精修。
---

# 比亚迪集团办公海报制作 Skill（`byd-poster-maker-v2` · 灵活画布内网版）

> **核心理念**：提供 **120 张离线无字底图 + 9 套 WOFF2 字体 + 12 套精选情绪色板 + 12 套配色解耦 CSS 范本 + 离线原子工具 + 强 DOM 美学裁判**。路径统一以 `<SKILL_ROOT>` 引用，禁止混读旧版 Skill。

---

## 一、不可违背的业务与合规红线

1. **全集团去部门化**：严禁默认写死部门名或「BYD」；机构/品牌署名严格来自用户输入，未提及则留空不显示。
2. **事实零虚构，表达善提炼**：时间、地点、讲师、主办方、大纲、奖品、参与要求等事实源自用户输入，严禁无中生有编造大纲板块凑字数；长文本/文档须提炼浓缩为短句与要点卡片（忌大段照搬），精简输入可克制润色并用 `3:4` 紧凑构图兜底。
3. **二维码默认关闭**：仅用户提供真实链接或上传二维码时渲染，绝不虚构假二维码或联系方式。
4. **品牌 VI 纯增量（Opt-In）**：默认用底图取色或情绪色板；仅用户明确要求官方 Logo/标准色时才调 `canvas_tools.py brand`。
5. **100% 纯内网离线**：HTML 禁用 `http/https` 外链；图片用本机 `file:///` 或内联 SVG/Data URI。
6. **极模糊输入一次性追问**：缺主题、时间、地点等刚需事实时，一次性追问 3~4 项后再出图；事实齐全直接执行。

---

## 二、两条执行通道（自主择优）

### 通道 A：自由画布通道（Canvas Path · 默认主力）
适用：**培训宣传（讲师照）、高密度通知（>4 条目或奖品图）、群发精简海报、多画幅（`3:4 / 9:16 / 16:9 / 1:1 / 2.35:1`）与多轮精修**。

1. **拿原子资源与按需选范本**（Windows 用 `python`，Linux 用 `python3`；路径含中文/空格加双引号）：
   - 查底图并拷贝拼图到工作区：`python3 "<SKILL_ROOT>/scripts/canvas_tools.py" list-heroes --scenario <id> --copy-sheet "<SESSION_DIR>"`（`01_external_recruitment` ~ `08_event_recruitment`；用 `read_image` 看返回的 `sheet_path` 选图）。
   - 查 12 套配色解耦 CSS 范本（起手式参考，可 100% 自由改写）：`python3 "<SKILL_ROOT>/scripts/canvas_tools.py" list-recipes [--get <recipe_id>]`（每次只按需读 1 套）。
   - 底图取色 + 推荐情绪色板：`python3 "<SKILL_ROOT>/scripts/canvas_tools.py" palette "<hero_path>"`（亦可用 `mood-palette --list` 或 `mood-palette <id>` 取 7 清爽 + 2 温润 + 3 深色高阶色板 CSS 变量）。
   - 本地商用字体 CSS：`python3 "<SKILL_ROOT>/scripts/canvas_tools.py" font-css`
   - 离线二维码（仅给网址时）：`python3 "<SKILL_ROOT>/scripts/canvas_tools.py" qrcode "<url>"`；品牌 VI（仅 Opt-In 时）：`brand <id> [--dark]`
   - 讲师白底/纯色照一键离线去底破框：`python3 "<SKILL_ROOT>/scripts/canvas_tools.py" portrait-cutout "<in>" "<SESSION_DIR>/assets/speaker_cut.png"`
   - 可选文生图与去水印：默认优先 120 张离线底图；仅用户要求定制或离线池无匹配时调 `text2img-drawer`（Prompt 写明主视觉偏上/右、文字区自然羽化留白、无文字；失败即回退离线池）。带水印素材**一步清理**：
     `python3 "<SKILL_ROOT>/scripts/canvas_tools.py" clean-image "<raw>" "<SESSION_DIR>/assets/<name>.png" --size 640 --white-bg`

2. **编写自包含 HTML/CSS**（草稿保存 `<SESSION_DIR>/draft_v1.html`）：
   - **按信息量选画幅**：**默认统一用修长的 `9:16`（`1080×1920`）**（活动、派对、招聘、议程、喜报、培训全按标准海报比例）；**仅当信息极简（≤3 项，如仅主题+讲师+时间）时自动切 `3:4`（`1080×1440`）**防空洞；大屏 `16:9`、方图 `1:1`、横幅 `2.35:1` 按需选用。根容器带 `class="poster-canvas"`。
   - **字号与字体底线（1080px 画布）**：标签 ≥ `24px`（用胶囊徽章/高对比色），正文/日期 ≥ `32px`，姓名 ≥ `44px`，主标题 ≥ `76px`。`--font-display` 仅用于主标题；日期/时间/正文必用 `--font-sans` 并加 `letter-spacing: 0.04em`。
   - **底图融合与破框构图**：严禁“顶部硬切小图 + 底部大白板 + 宽大空心白卡片”；用满版底图+柔光渐变遮罩，或顶部大图+渐变羽化过渡；讲师照配合 `portrait-cutout` 与圆弧几何背板破框叠加；奖品/二维码用 `object-fit: contain` 配柔白框。
   - **去重与豁免**：顶部短标加 `data-slot="brand_mark"/"org_name"/"kicker"`；多场次同时段等合法重复加 `data-allow-dup="true"`。

3. **离屏渲染与 DOM 美学裁判（必跑）**：
   ```bash
   python3 "<SKILL_ROOT>/scripts/render_and_inspect.py" "<SESSION_DIR>/draft_v1.html" "<SESSION_DIR>/poster_final.png" --scale 2 --auto-long --jpg
   ```
   - 内置 Linux 容器安全启动参数，同步导出高清 PNG 与群发 `_share.jpg`，返回真实 `pngWidth`/`pngHeight`。
   - **核字靠 DOM `renderedText`**；`ERROR` 或外链拦截必改；`WARN` 分类处理：`FONT_TOO_SMALL` / `WEAK_HIERARCHY` / `HOLLOW_CARD` / `CHINESE_ORPHAN_WRAP` / `LAYOUT_IMBALANCE` / `CANVAS_AUTO_EXPANDED` 优先优化排版，合法重复事实加 `data-allow-dup="true"` 即可。

4. **多模态视觉终检（强制调用 `read_image`，`Max Retry <= 2`，绝不阻塞）**：
   - 调 `read_image` 审 `<SESSION_DIR>/poster_final.png`，逐项自查 **5 问**：① 手机缩略图视角主标题是第一眼焦点吗？② 底图与文字区无硬切割裂吗？③ 无大片空心大白框且人像无裁切吗？④ 日期数字无粘连吗？⑤ 像设计海报而非 Word 文档吗？任一不达标即微调 1 轮。**未调用 `read_image` 严禁声称已检查**。
   - **熔断放行**：`read_image` 不可用/报错或重试满 `2` 次，**立即放行交付当前最佳成品**。

5. **交付与多轮精修**：
   - 先定版再登记产物；按真实 `pngWidth × pngHeight` 汇报画幅，Markdown 展示成品（群发附 `_share.jpg`）。
   - 多轮修改基于 `draft_vN.html` 另存 `draft_v(N+1).html` 重渲至 `poster_final.png`（不改终稿路径防登记冲突）。

---

### 通道 B：标准快车道（Fast Path · 可选）
仅当需求为**常规 `9:16` 竖版、条目 ≤ 4 条、无讲师照/奖品图**且用户想先看 `2×3` 选版时可用：
- 选版：`python3 "<SKILL_ROOT>/scripts/multi_variant.py" "<SESSION_DIR>/brief.json" "<SESSION_DIR>/variants" --hero-rows 2`
- 落盘：`python3 "<SKILL_ROOT>/scripts/patch_poster.py" init "<SESSION_DIR>" "<SESSION_DIR>/poster_state.json" --scale 2`
- 超出固定原型的复杂修改，直接读 `<SESSION_DIR>/poster.html` 转入 **通道 A** 精修。
