---
name: byd-poster-maker-v5
license: Proprietary
description: 比亚迪集团桌面智能体办公海报制作 Skill（v5.1 离线版）。大模型仅输出 ~35 行 poster_spec.json，经确定性编译器与浏览器内存零寡字自愈一步直出 @2x 高清海报（支持 9:16/3:4/1:1/4:3/16:9/2.35:1 六大画幅、01~11 全场景 264 张唯一底图及二维码/讲师照/自带底图）。
---

# 比亚迪集团办公海报制作 Skill（`byd-poster-maker-v5`）

用结构化 spec 驱动编译与渲染。路径统一用 <SKILL_ROOT>。

## 一、业务与合规红线

1. **去部门化**：禁写死部门名或「BYD」；`org_name` 严格取自输入，未提填 `""`。
2. **零虚构，三步减法**：时间、地点、讲师、大纲、奖品、规则禁编造；长文浓缩为「第一眼主标（每行 5~8 字）→ 第二眼副标/嘉宾 → 第三眼卡片（≤4 条）+ 单行底栏」。
3. **二维码默认关闭**：仅提供真实 URL 或二维码图时填 `qr_source`，否则填 `null`。
4. **品牌 VI（Opt-In）**：默认 `brand.opt_in: false`；仅明确要求官方 Logo/标准色时开启。
5. **100% 离线**：严禁任何 `http/https` 外链。
6. **极速直出（免拦双墙）**：仅缺刚需事实时一次性追问 2~3 项；**核心事实够用时直接出图，不先弹选型墙**（仅主动要求挑风格/色板时调 `poster_cli.py pickers --copy-to "<SESSION_DIR>"`）。

## 二、标准极速出图流水线

### Step 1：按语义锁检索底图（或接入用户素材）
- **内置底图检索（默认）**：
  `python3 "<SKILL_ROOT>/scripts/poster_cli.py" search-heroes --scene <01..11> --aspect <画幅> --context "<主题词>"`
  01~08 办公，09 传统/法定节日，10 元旦/妇女节，11 程序员节/品牌日/工程师文化节（节前安全自动回退 07）。按描述与画幅选 `hero_id`；短贺词用 `S1`（支持 `clean_left`/`micro_stagger`/`vertical_rl`），省略 `mood` 自动配宣纸朱砂/青黛/暖陶/鎏金与宋明字体。
- **用户自带底图 / 讲师照 / 二维码图 / 奖品图**：路径直填 `spec.json`，`media_pipeline` 自动完成人像圆拱防毛边入框、二维码截图净边、陌生横图全宽保主体+上下边缘同色延伸及避撞吸色。
- **文生图兜底（默认关闭）**：仅离线 264 图库无匹配且强制要求特定画面时调 `text2img-drawer`（主体居下/右、50% 留白、零文字；失败回退离线库）。

### Step 2：编写 `<SESSION_DIR>/spec.json`
完整字段枚举见 `<SKILL_ROOT>/references/spec-schema.md`：
- **6 大画幅（`canvas.aspect`）**：默认 `9:16`（3~5 项）；精简信息（≤3 项/邀请函/单讲师）用 `3:4`；方图 `1:1`；横版展板/投影 **`4:3`**；会议大屏 **`16:9`**；公众号横幅 `2.35:1`（横版自动转译为左右分栏）。
- **4 大骨架（`canvas.skeleton` · 单一破序原则）**：
  - `S1_full_focal`：满版留白（`headline_style`: `"micro_stagger"` 37% 偏心错位 / `"vertical_rl"` 右偏竖排配 `seal` 印章 / `"bouncy_wave"` 户外波浪跳跃字）；
  - `S2_asymmetric_2_1`：黄金 `2/3 : 1/3` 分栏（明度羽化、次要区压灰、讲师圆拱窗、静物自动下移避字）；
  - `S3_editorial_siderail`：主图不虚化 + 单侧书刊信息轨（`4:3` / `16:9` 默认）；
  - `S4_spine_cascade`：左侧纵向标尺/发光时间轴贯穿，或全画幅游园奖品流线串联。
- **5 套异质字体包（`canvas.font_pack`，与 14 套 `mood` 色板解耦）**：
  `T1_sculptural_serif`（宋体×文楷×黑体）｜`T2_oriental_ceremony`（明朝体×文楷×黑体）｜`T3_kinetic_tech`（得意黑×文楷/Barlow×黑体）｜`T4_playful_lively`（黄油体×文楷×黑体）｜`T5_strict_authority`（特许全黑体高压红线）。
- **7 大积木（`third_eye.block_type`）**：`hairline_job_rows`、`grid_3_cards`、`matrix_2x2`、`numbered_alert_bars`、`timeline_spine_list`（重点标 `"featured": true`）、`prize_stagger_stage`、`chart_kpi_combo`。

### Step 3：一步编译 + 内存自愈 + `@2x` 渲染
```bash
python3 "<SKILL_ROOT>/scripts/poster_cli.py" build "<SESSION_DIR>/spec.json" "<SESSION_DIR>/poster_final.png" --jpg
```
- 浏览器内存 `Auto-Fit` 自动消除全域 `1~2` 字残尾寡行，同步导出 PNG 与 `_share.jpg`。
- **聚焦看图快检（1 次硬熔断，不阻塞）**：若启用 `read_image`（内置标定底图可快过，上传自定义底图/照片重点检），仅对照 **3 问**扫一眼成品：① 背景物体挡大字或边缘人物被切半边？② 上下突兀大块死空隙？③ 字糊在亮斑上看不清？无硬伤直出；有硬伤仅许调 `hero_offset_y` / `block_offset_y` 重渲 **1 次**立即交付（禁循环第 3 次；未启用直接放行，未调用禁声称已看图）。

### Step 4：交付与 微调
- 按真实 `pngWidth × pngHeight` 汇报画幅，展示成品并**附 1 行微调引导**（可秒调位置/标题大小、换骨架/色板/画幅或加码）。
- **多轮 3 秒精修**（终稿固定 `poster_final.png`）：改字、调偏移旋钮（`backdrop.hero_offset_y`、`third_eye.block_offset_y`、`first_eye.headline_scale`）、换色板/骨架/画幅直接改 `spec.json` 重跑 `build`；超纲自由样式直接改 `<SESSION_DIR>/draft_v1.html` 调 `poster_cli.py render-html "<SESSION_DIR>/draft_v1.html" "<SESSION_DIR>/poster_final.png" --jpg`。
