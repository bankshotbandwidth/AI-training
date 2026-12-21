---
name: byd-poster-maker-v5
license: Proprietary
description: 比亚迪集团桌面智能体办公海报制作 Skill（v5.3 离线版）。大模型输出 ~35 行 poster_spec.json，经编译器与内存自愈/对比度复核/事实完整性裁判直出 @2x 高清海报（支持六大画幅、01~11 全场景 264 张唯一底图及二维码/讲师照/自带底图）。
---

# 比亚迪集团办公海报制作 Skill（`byd-poster-maker-v5`）

用结构化 spec 驱动编译与渲染。路径统一用 `<SKILL_ROOT>`。

## 一、业务与设计红线

1. **去部门化**：禁写死部门名或「BYD」；`org_name` 严格取自输入，未提填 `""`。
2. **零虚构，一事实只放一处**：时间、地点、讲师、大纲、奖品禁编造；**同一事实（讲师/时间/地点）全图只出现一次，禁在副标、人像名牌、卡片与底栏重复抄写**。有 ≥2 条实质大纲/岗位/议程才开卡片；**若仅有标题+嘉宾+时间地点（无大纲），直接用 `3:4` + `block_type: "none"` 大方留白（嘉宾只放 `portrait`，时间地点只放 `footer`），绝不拆词凑卡片**。
3. **二维码默认关闭**：仅提供真实 URL 或二维码图时填 `qr_source`，否则填 `null`。
4. **品牌 VI（Opt-In）**：默认 `brand.opt_in: false`；仅明确要求官方 Logo/标准色时开启。
5. **100% 离线**：严禁任何 `http/https` 外链。
6. **极速直出（免拦双墙）**：仅缺刚需事实时追问 2~3 项；**事实够用直出，不先弹选型墙**（仅主动挑风格/色板时调 `poster_cli.py pickers --copy-to "<SESSION_DIR>"`）。

## 二、标准极速出图流水线

### Step 1：按语义锁检索底图（或接入用户素材）
- **内置底图检索（默认）**：
  `python3 "<SKILL_ROOT>/scripts/poster_cli.py" search-heroes --scene <01..11> --aspect <画幅> --context "<主题词>" [--has-portrait]`
  01~08 办公，09 传统节日，10 元旦/妇女节，11 程序员节/品牌日/工程师文化节（节日期间安全/保密自动回退 07）。**带真人照片时加 `--has-portrait`**（优先柔焦光影底图，避开右侧密集工程线框与人像打架）。短贺词用 `S1`，省 `mood` 自动配节庆色板与宋明字体。
- **自带底图 / 讲师照 / 二维码图 / 奖品图**：路径直填 `spec.json`，`media_pipeline` 自动完成圆拱入框、二维码净边、横图保主体边缘延伸及吸色。
- **文生图兜底（默认关）**：仅 264 图库无匹配且强制要求特定画面时调 `text2img-drawer`（50% 留白、零文字；失败回退离线库）。

### Step 2：编写 `<SESSION_DIR>/spec.json`
完整字段与「有大纲 vs 无大纲留白」双范式见 `<SKILL_ROOT>/references/spec-schema.md`：
- **6 大画幅（`canvas.aspect`）**：默认 `9:16`（3~5 项）；精简信息（≤3 项/邀请函/单讲师无大纲）用 `3:4`；方图 `1:1`；横版 **`4:3`** / **`16:9`**；横幅 `2.35:1`。
- **4 大骨架（`canvas.skeleton` · 单一破序原则）**：
  - `S1_full_focal`：满版留白（`headline_style`: `"micro_stagger"` 37% 偏心 / `"vertical_rl"` 右偏竖排配 `seal` 印章 / `"bouncy_wave"` 户外跳跃字）；
  - `S2_asymmetric_2_1`：黄金分栏（明度羽化、次要区压灰、讲师圆拱窗+柔光衬底、无卡片时自动通铺留白）；
  - `S3_editorial_siderail`：主图去雾通透 + 单侧单列书刊轨（`4:3` / `16:9` 默认，自动换边并保嘉宾照）；
  - `S4_spine_cascade`：纵向标尺/卡片内聚时间轴，或游园奖品流线串联。
- **5 套异质字体包（`canvas.font_pack`，与 14 套 `mood` 解耦）**：
  `T1_sculptural_serif`（宋×楷×黑）｜`T2_oriental_ceremony`（明朝×楷×黑）｜`T3_kinetic_tech`（得意黑×楷/Barlow×黑）｜`T4_playful_lively`（黄油×楷×黑）｜`T5_strict_authority`（全黑体红线）。
- **7 大积木（`third_eye.block_type`）**：`none`（留白）、`hairline_job_rows`、`grid_3_cards`、`matrix_2x2`、`numbered_alert_bars`、`timeline_spine_list`（重点标 `"featured": true`）、`prize_stagger_stage`、`chart_kpi_combo`。

### Step 3：一步编译 + 内存自愈 + 看图审稿
```bash
python3 "<SKILL_ROOT>/scripts/poster_cli.py" build "<SESSION_DIR>/spec.json" "<SESSION_DIR>/poster_final.png" --jpg
```
- 内存 `Auto-Fit` 消残尾、像素对比度自愈并核验事实/附件零遗漏（超量自动延展长图），导出 PNG 与 `_share.jpg`。
- **看图审稿（首版必看 1 次，不阻塞）**：若启用 `read_image`，**首版出图后必调 1 次审视成图**，查 **3 问**：① 有无线条/物体穿字，或真人照片压在杂乱线框上打架？② 讲师/时间/地点是否跨区重复啰嗦？③ 上下有无死空隙或字糊亮斑？无问题直出；有问题改 `spec.json`（换柔和底图、删重复卡片设 `"none"` 或调偏移）重跑 `build` **最多 1 次**交付（禁第 3 次；未启用直放行，未调禁称已看图）。

### Step 4：交付与微调
- 按真实 `pngWidth × pngHeight` 汇报画幅，展示成品并**附 1 行微调引导**。
- **多轮 3 秒精修**（终稿固定 `poster_final.png`）：改字、调旋钮（`hero_offset_y`、`block_offset_y`、`headline_scale`）、换色板/骨架/画幅改 `spec.json` 重跑 `build`；超纲样式改 `<SESSION_DIR>/draft_v1.html` 调 `poster_cli.py render-html "<SESSION_DIR>/draft_v1.html" "<SESSION_DIR>/poster_final.png" --jpg`。
