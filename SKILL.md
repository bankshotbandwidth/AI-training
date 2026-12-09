---
name: byd-poster-maker
license: Proprietary
description: 比亚迪集团桌面智能体办公海报制作 Skill。支持外部招聘、内部招聘、活动议程、商务邀请函、培训宣传、产品上线、安全合规、活动招募 8 大高频场景及长尾自定义海报。默认采用「120 张高质感离线无字底图 + 6 大画廊级构图原型 + 多画幅乐高积木引擎」双引擎架构，支持纯内网离线渲染、离线底图自动取色、5 维 DOM/中文寡字硬检、多模态视觉终检、Opt-In 7 大品牌 VI/矢量 Logo 与三引擎统一多轮锁版微调。
---

# 比亚迪集团办公海报制作 Skill（byd-poster-maker）

## 配套视觉能力
- **`multimodal_understanding`（多模态视觉质检工具）**：读取本地生成的海报 PNG，按对比度、排版均衡、文案完整与底图质量 4 项标准进行视觉终检与方案择优；
- **`text2img-drawer`（文生图工具，可选增强）**：仅当 120 张离线底图池无法满足特殊创意主题时，用于生成无文字主视觉底图。

## 中台通用去部门化与视觉红线（务必遵守）
1. **严禁默认署名开发部门**：本 Skill 面向全集团各事业部、子品牌（王朝、海洋、腾势、方程豹、仰望、弗迪、研究院、职能部门等）通用，**严禁默认写死「大数据管理部」「AI 研发中心」或硬编码「BYD」**。`brand_mark` 与 `org_name` 必须严格提取自用户输入；未提及则留空自动隐藏。
2. **二维码严格可选（默认关闭）**：仅当用户明确上传二维码图片或提供报名/投递链接时设置 `qrcode.enabled = true`，否则默认 `false`，绝不虚构假二维码。
3. **默认必须配视觉底图（淘汰无图纯前端硬排版）**：所有海报默认均从 `assets/curated_heroes/manifest.json`（8 场景 × 15 风格 = **120 张**明亮通透、现代建筑/插画/丝绸陶瓷无字底图）匹配底图，**禁止默认使用无配图纯前端模板**，确保每一张成品均达到画廊级视觉上限。
4. **品牌 VI / 矢量 Logo 纯增量（Opt-In）**：默认不接管配色（优先使用 `color_extractor.py` 离线底图自动取色）；仅当用户明确要求使用集团或子品牌官方 Logo / 标准色时，才开启 `use_brand_logo: true` / `use_brand_palette: true`（支持 `byd`、`denza`、`yangwang`、`fangchengbao`、`findreams`、`dynasty`、`ocean` 7 大品牌双底色矢量 SVG）。

## 适用触发场景
- **8 大标准场景**：外部招聘、内部招聘、活动议程、商务邀请函、培训宣传、产品上线、安全合规、活动招募；
- **长尾自定义场景**：任何其他办公宣发、战报喜报、行政通知、社团活动海报；
- **多轮修改请求**：对当前会话已生成海报提出改字、换构图原型、换色/套用品牌 VI、增删二维码、回滚上一版等微调需求。

---

## 核心执行流程（严格遵循 5 步闭环）

### 第一步：意图判别与会话路由
检查当前会话工作区 `workspace/<session_id>/poster_state.json` 是否已存在：
- **若已存在且用户提出局部修改**（如“把时间改成 15:00”“换成杂志编辑风”“加上腾势官方 Logo”“去掉二维码”“回退上一版”）→ 直接跳至 **第五步（三引擎统一增量 Patch 微调）**，**严禁推翻重做或重抽底图**。
- **若为首次制作海报**（**严禁手写 HTML/CSS 从零拼排版，必须严格调用内置脚本引擎**）：
  1. 读取 `assets/curated_heroes/manifest.json`、`references/copywriting-rules.md` 与 **`references/brief-example.json`**（直接复制其中的 `archetype_example` 或 `compose_example` 完整字段模板进行填槽，切勿凭空猜测字段名，切勿将 `brand_mark` / `org_name` 与 `kicker` 填成重复文字）；
  2. **信息完整性判定（极模糊输入一次性追问门禁）**：
     - 若用户输入极度模糊，缺少该场景**核心刚需事实**（如只说“帮我做张海报/招聘海报/活动海报”，缺少主题、时间、地点、岗位或核心卖点等），**严禁脑补虚构时间、地点、联系人或数据**；请对照 `references/copywriting-rules.md` 的「8 大场景缺项一次性追问清单」，**一次性**用简洁清单追问最关键的 3~4 项核心信息（可顺带询问是否需放二维码或指定品牌 Logo），收到回复后再继续出图；
     - 若核心事实已齐全、仅缺个别次要项（如是否加二维码、落款署名），**不要阻塞出图**，直接进入下一步并在发选版速览图的同一轮中顺带确认；
  3. 识别对应场景 ID（`01_external_recruitment` ~ `08_event_recruitment`，或 `custom`），并将用户长文本浓缩为符合字数预算的海报文案草稿；
  4. **底图匹配**：优先从该场景 `hero_06 ~ hero_15`（浅色明亮现代扩展包）或 `hero_01 ~ hero_05` 中按主题匹配 1 张最契合的离线无字底图（避免暗黑赛博风，除非用户明确指定暗黑科技/黑金晚宴）；
  5. **二维码判定**：仅当用户提供了二维码图片或链接时启用 `qrcode.enabled = true`，否则默认 `false`。
  6. **一轮确认（首次出图必选门禁 — 严禁跳过选版）**：
     - 常规 `9:16` 竖版海报（条目 ≤ 4 条）：**首次出图严禁跳过选版直接定稿**（仅当用户明确说明“直接出图/不用选版”时允许跳过）。必须先将完整 brief JSON 写入 `workspace/<session_id>/brief.json`，再调用 `python3 scripts/multi_variant.py workspace/<session_id>/brief.json workspace/<session_id>/variants --hero-rows 2`（Windows 可用 `python`），一键产出 **2 张最契合底图 × 每张 3 套精选构图风格** 的 6 方案矩阵速览卡 `variants_picker.png`（每个方案底部自动标注 `底图 #01~#15`），用 Markdown 图片语法直出给用户，并附极简引导：
       > “请直接回复方案编号（如 **`1~6`**）选用成品；想看本场景全部 15 款背景回复 **`看底图`**（0 秒展示 `assets/curated_heroes/<scenario_id>/heroes_sheet.jpg`）；想看全部 6 种构图原型回复 **`看全部6版式`**。”
     - 若用户回复 **`看底图` / `换背景`**：立即用 Markdown 图片语法 0 秒直出 `assets/curated_heroes/<scenario_id>/heroes_sheet.jpg`，让用户看图报编号 `1~15` 秒换底图！

---

### 第二步：双引擎路由生成自包含 HTML（全部接入 `patch_poster.py` 持久化）

#### 分支 A（默认主引擎）：6 大画廊级构图原型（常规 `9:16` 且条目 ≤ 4 条）
绝大多数手机竖版海报默认走本分支（`engine = "archetype"`），彻底告别单一模板感，内置离线底图自动取色、文字安全区检测与 `flex: 1` 零底部死白：
1. **6 套精选构图原型**（`scripts/layout_archetypes.py`）：
   - `full_bleed_overlay`（整版出血大片压字，自动找画面留白区压大标题 — 适合招聘、活动大片、户外徒步）
   - `editorial_magazine`（杂志编辑风，顶部巨型标题 + 居中画幅 + 双栏细排 — 适合峰会议程、高校宣讲、论坛培训）
   - `vertical_oriental`（新中式竖排诗意风 + 朱红印章 — 适合国潮雅集、文化茶叙、东方美学邀约）
   - `mega_number`（280px 巨型数字视觉锚点 — 适合产品版本发布、黑客松 48H、100% 安全合规）
   - `diagonal_kinetic`（斜切动感赛事风 — 适合健康跑、羽毛球赛、活力校园活动）
   - `ceremonial_center`（细线双框居中仪式感画框 — 适合 VIP 品鉴晚宴、答谢宴、私享茶叙）
2. **用户拍板后（或明确跳过选版时）渲染定稿并落盘状态**：参照 `references/brief-example.json` 中的 `archetype_example`，将选定方案的 brief JSON（含 `"engine": "archetype"`, `"archetype": "<原型名>"`, `"hero_path": "<离线底图绝对路径>"`）写入 `workspace/<session_id>/poster_state.json`，然后执行（Windows 用 `python`，Linux/macOS 用 `python3`）：
   ```bash
   python3 scripts/patch_poster.py init workspace/<session_id> workspace/<session_id>/poster_state.json --scale 2
   ```

#### 分支 B（专业扩展引擎）：多画幅 / 长列表 / 复杂图表乐高积木引擎（`engine = "compose"`）
当满足以下**任意一条硬条件**时，自动路由至 `scripts/compose_blocks.py`（同样配 120 张离线底图、离线自动取色、`flex: 1` 零死白与 4 种页脚风格）：
1. **条目数 > 4 条（防截断硬规则）**：例如 **6 岗位多职位招聘**、超过 4 段的完整峰会议程 → 必须走 `compose` + `"auto_long": true`，绝不让 6 原型静默截断信息；
2. **非 `9:16` 画幅**：`3:4` 社群卡、`16:9` 会议室大屏欢迎页、`1:1` 方图、`2.35:1` 公众号头图；
3. **复杂结构化积木与用户附图（零破坏 6 套原型）**：
   - 包含 `media_gallery`（**用户上传的 1~6 张奖品图/礼品图/活动花絮图**，支持 `fit="contain"` 商品防裁切柔白橱窗与 `fit="cover"` 实景相框，≥4 张自动配 `auto_long: true`；走本分支可确保 6 套高阶构图原型完全不被破坏）；
   - 或包含 `svg_bar_chart`（矢量柱状图）、`comparison`（新旧对比表）、`guest_wall`（嘉宾头像墙，支持 `photo_path`）、`kpi_wall`、`process_steps`、`quote_callout` 等组合块（遵循 `references/lego-blocks-spec.md`）。
- **用户上传现成二维码图片**：分支 A（6 套原型）与分支 B（乐高积木）均原生支持两种二维码模式——网址自动转离线矢量 SVG（`qrcode.value`）或直接挂载用户上传的二维码截图（`qrcode.image_path` / `source_type="image"`，自动白底圆角 `object-fit: contain` 防裁切）。
- 同样将 spec JSON（含 `"engine": "compose"`）写入 `workspace/<session_id>/poster_state.json` 并通过 `python scripts/patch_poster.py init workspace/<session_id> workspace/<session_id>/poster_state.json --scale 2` 渲染落盘。

> **（可选实时生图）**：仅当 120 张离线底图无法覆盖用户特殊创意主题时，可调用 `text2img-drawer` 生成无文字底图保存至 `workspace/<session_id>/assets/hero.jpg` 并传入 `hero_path`；若生成失败则立即回退使用 120 图离线池匹配底图。

---

### 第三步：纯内网离屏渲染与 DOM 强硬检（必跑）
`patch_poster.py init` 会自动调用 `scripts/render_and_inspect.py` 完成本机 Edge/Chrome/Chromium 离屏 `@2x` 渲染与 DOM 硬检（如需单独重跑：`python3 scripts/render_and_inspect.py workspace/<session_id>/poster.html workspace/<session_id>/poster_v1.png --scale 2 --auto-long`）。
解析返回的 JSON 报告：
- **文案完整性核验（零 OCR 误差）**：直接核对报告中的 `renderedText`（页面真实 `innerText`）是否包含全部关键事实与无未替换占位符，**严禁用多模态工具充当 OCR 反复读小字**；
- 若 `externalUrlsBlocked` 非空 → 立即删除外网链接；
- 若出现 `MISSING_ASSET`（声明的图片路径不存在）、`BROKEN_IMAGE`、`TEXT_COLLISION`、`OUT_OF_BOUNDS_HORIZONTAL`、`CANVAS_VERTICAL_OVERFLOW` → 立即精准修复对应路径/配置并重跑；
- 若出现 `DUPLICATE_HEADER_TEXT` 或 `DUPLICATE_CONTENT_TEXT`（抬头或正文跨块出现重复信息条目）→ 立即去重后重跑；
- 若出现 `CHINESE_ORPHAN_WRAP`（中文标题末行单字寡行）或 `LAYOUT_IMBALANCE`（底部大块空白失衡）→ 精简 1~2 字或调整区块留白后重跑。

---

### 第四步：多模态视觉终检（调用 `multimodal_understanding`，`Max Retry <= 2`，严禁阻塞导出）
DOM 硬检全绿后，调用 `multimodal_understanding` 审视 `workspace/<session_id>/poster_vN.png`，**只核查视觉层面 3 项**（纯改少量文字且 DOM 硬检全绿时可跳过以实现秒出）：
1. **对比度可读性**：是否存在浅底浅字、深底暗字或底图花哨遮挡正文；
2. **排版均衡与裁切**：视觉重心是否均衡、主体/人像是否被异常裁切；
3. **底图质量熔断**：若底图存在明显畸变伪影，更换 120 图离线池中另一张底图重出。

> **⚠️ 严禁阻塞图片导出（熔断放行铁律）**：若 `multimodal_understanding` 未启用、报错（如 502/超时）、或视觉优化重试已达 `2` 次上限仍未完全通过，**必须立即放行交付当前最佳 PNG**（附一句简要风险说明即可），**严禁陷入死循环或拒绝向用户输出成品图**。

终检通过（或触发熔断放行）后，在聊天框**直接使用 Markdown 图片语法**展示最终高清成品图：
```markdown
![成品海报](<绝对路径>/workspace/<session_id>/poster_vN.png)
```
并附一句提示：“如需微调文字、切换构图风格、套用品牌官方 VI/Logo、增删二维码或回退版本，直接回复告诉我即可秒级重出。”

---

### 第五步：三引擎统一无损增量微调（Patch Engine）
用户对已交付海报提出修改时，严禁重写整个项目，直接调用 `scripts/patch_poster.py`（自动识别当前会话的 `archetype` / `compose` / `template` 引擎，原版式锁底图秒级重出）：
- **改文案/改时间/改议程**：
  `python3 scripts/patch_poster.py patch-text workspace/<session_id> --set title="新标题" --set items[0].time="15:00"`（`compose` 引擎改积木内字段时使用 `blocks[N].items[0].time="15:00"`）
- **一键切换 6 大构图原型（锁文案锁底图）**：
  `python scripts/patch_poster.py patch-style workspace/<session_id> --archetype editorial_magazine`
- **改配色 / 套用比亚迪及 7 大子品牌官方 VI 与高清矢量 Logo（Opt-In）**：
  `python scripts/patch_poster.py patch-style workspace/<session_id> --brand <byd|denza|yangwang|fangchengbao|findreams|dynasty|ocean> --brand-logo`（`--no-brand-logo` 可随时切回纯文字）
- **增加、替换或移除二维码（支持网址转码 & 上传现成二维码图片）**：
  `python scripts/patch_poster.py patch-qr workspace/<session_id> --enable --url "https://..." --caption "扫码报名"` 或 `--enable --image "<本地二维码图片路径>" --caption "扫码进群"` 或 `--disable`
- **回滚历史版本**：
  `python scripts/patch_poster.py rollback workspace/<session_id> --rev 1`
