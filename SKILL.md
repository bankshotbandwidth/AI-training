---
name: byd-poster-maker-v3
license: Proprietary
description: 企业海报制作，支持自由 HTML 画布、离线精确图表、多方案选版、视觉复核和局部改稿。V4 候选沿用 v3 安装名。
---

# 企业办公海报

全程离线，HTML 禁止外链。部门、品牌、讲师、日期、名额、规则和数据均来自用户，不默认署名或补写星期、口径。不编职责、口号、限制或领奖方式。只写时不添角标。纯文字列表不造数作图。长文只提炼确认要点。仅真实网址或上传码可放二维码，用途只写一次，无副标。仅明确要求时启用品牌 VI。
极模糊输入先一次问清刚需事实。首次展示双墙等确认，仅多轮修改或用户指定上传的底图、参考海报直接仿作时免展。

### 通道 A · 自由画布（默认）
排版前从原文或确认稿冻结会话内 `facts.json`，如 `{"required_groups":[{"id":"s1","keep":["14:00","致辞"],"exact":true}],"required_text":["主题"],"required_assets":["照片.jpg"]}`。仅列必保项，冲突集中问，长文只核已确认要点。短原文可用 facts.txt 替代。议程用 exact 防止额外补写说明。每组独立卡标 `data-fact-group="s1"`；共享时间标 `data-fact-shared="s1 s2"`。必显图用 img，参考图除外。禁止从成品倒推或放宽清单，改稿只改用户指定项。

一稿一焦点。按 directions 取景，标题沿主体轮廓或净区按意群分行。人文题用 --font-art-serif，运动用 --font-display，数据用粗黑。墨字为主，--detail 点睛，少卡片。机构、题名与每张照片只用一次，禁止印画幅比例。实物图签和原码用途按 asset_labels 贴图同组，容器写 data-asset-group="对应id"，费用另列。日期地点标 data-role="date"/"venue"。战报期间、单位紧贴结果。

1. **取资源**。子命令接在 `python3 "<SKILL_ROOT>/scripts/canvas_tools.py"` 后。
   - 首次 `prepare picker --session "<SESSION_DIR>"`，展示 recipes_sheet.jpg 与 palettes_sheet.jpg，推荐 1–2 组，等待确认。
   - 确认后 `prepare assets --session "<SESSION_DIR>" --recipe <id> --mood <id> --scenario <目录> --aspect <比例>`，--subject 物象，--exclude 排除词，--hero 指定图，--zone 留白，--lines 正文行数，--no-frame 关闭图框。照片逐张 --sample（不要码）。--color-mode 默认 hybrid，主动选色 locked，随图 photo，明确自定色加 --custom-color。读 recipe.html、fonts.css、palette.css。按 tones 选入画素材，根写 data-tone="对应id"，文字色块用变量，自配或指定色省略属性。换图同步改色源，回退图不充当实景。
   - 参考图用 read_image 看构图及 palette 取色，禁抄文案或品牌。网址用 qrcode 或 --qr，讲师去底用 portrait-cutout，Logo 用 brand。
   - 精确图表用 `chart --type kpi --data '<数组>' -o chart.svg`。进度环一次传全部 label、value，保留小数，单位另传。排名和部分占比用 bar，多维同口径用 radar，donut 原始占比用 --mode share，计数用 --mode count。核实际类型、项数和源值，缺值先问。原样嵌入 embed 或 SVG，禁止手绘、重抄。
   - 优先用现有无字图或 `gen-hero "<out.png>" --style aurora_silk --mood <id> --aspect <ratio>`。仅具象定制调 text2img-drawer，失败回退并说明，必要时用 clean-image 清理。

2. **编写自包含 HTML/CSS**（草稿保存 `<SESSION_DIR>/draft_v1.html`）：
   - **画幅**：默认 9:16（1080×1920），两三项短稿用 3:4（1080×1440）；大屏 `16:9`、方图 `1:1`、横幅 `2.35:1` 按需选用。明确指定画幅优先，facts 中记 aspect 和 allow_long，默认 false。仅明确允许的竖图可扩高。根容器带 `class="poster-canvas"`。
   - **字号（宽1080px）**：标签≥ `24px`，正文/日期 ≥ `32px`，姓名 ≥ `44px`，主标题 ≥ `76px`。`--font-display` 仅用于主标题；日期/正文用 `--font-sans` 并加 `letter-spacing: 0.04em`。
   - **底图融合**：严禁“顶部硬切小图+大白板+空心卡”及**用 CSS/SVG 手绘简陋卡通/人物/3D 场景冒充主视觉**（缺主视觉用 120 图库或 `text2img-drawer`）；所有配图/人像必写 `object-fit: cover/contain` 防变形；实物露全，人物留头顶空间，破框才用 portrait-cutout。
   - **密度**：优先明亮场景，图上小字用实底配对色。短稿放大主图，不用 auto 推底。多附件用 9:16，先扣边距、文案、原码再分图高。地点共享只写一次，小标题紧贴正文。长地址另起一行用 text-wrap:balance，姓名防单字断行，长题按词拆分，标题保留标点。单组进度环或双图默认 3:4，单图表为主视觉，下沿留一成，双图上下排，图宽≥820px。纯金额用文字，严禁改成百分比。图表随 --mood，取色后传 --accent 色值，单位照原文，勿重复。
   - **去重与豁免**：顶部短标加 `data-slot="brand_mark"/"org_name"/"kicker"`；多场次同时段等合法重复加 `data-allow-dup="true"`。

3. **硬检与导出**。将字体、色板、SVG 和实际素材装入同一稿，使用 --footer-bg/--footer-fg、--on-badge、--accent-text。宿主已装配时只写排版和 embed。
   ```bash
   python3 "<SKILL_ROOT>/scripts/render_and_inspect.py" "<SESSION_DIR>/draft_v1.html" "<SESSION_DIR>/candidate_1.png" --scale 2 --jpg --facts "<SESSION_DIR>/facts.json" --stage 1 0
   ```
   核 facts、renderedText、issues，未覆盖如实说。硬错一次合改列数与间距，勿删事实、缩字或改比例。WARN 与 designWarnings 只修明显问题，禁止原样重试。每次请求成稿最多渲染 3 次。

4. **复核与发布**。用 read_image 看候选的焦点、层次、取景、遮挡和阅读舒适度，成品最多看 2 次。核字用原文、DOM 和图表源值。看图故障如实降级，未调用不得声称已检。硬检不通过只报具体缺项。通过后立即登记，勿为微调重绘，独立脚本用 `python3 "<SKILL_ROOT>/scripts/render_and_inspect.py" publish "<SESSION_DIR>/candidate_v1.json"`。按 delivery.json 对应版本登记 poster_final.png 和 poster_final_share.jpg，报真实 pngWidth × pngHeight，附一行微调引导。登记失败只补登记。

5. **改稿和计时**。草稿递增，基版取上次已发布版本。改字同步来源和局部 HTML；换色更新变量及依赖色板的图表和生成底图，保留原始照片和数据；回滚恢复对应稿及资产。预留重检与至少 25 秒发布。240 秒无稿停止探索，300 秒无合格稿简化构图，360 秒只做必要修复和交付，420 秒只查验或发布，480 秒停止并报实际状态。

### 通道 B · 可选快车道
仅当需求为**常规 `9:16` 竖版、条目 ≤ 4 条、无讲师照/奖品图**且用户想先看 `2×3` 选版时可用：
- 每任务仅一批预览，单独计数。主稿仍限 3 次渲染、2 次读图。选版：`python3 "<SKILL_ROOT>/scripts/multi_variant.py" "<SESSION_DIR>/brief.json" "<SESSION_DIR>/variants" --hero-rows 2`
- 仅展示 variants，数量不足如实说明，无合格稿转 A。选定后用其 brief_path 落盘：`python3 "<SKILL_ROOT>/scripts/patch_poster.py" init "<SESSION_DIR>" "<brief_path>" --scale 2`
- 超出固定原型的复杂修改，直接读 `<SESSION_DIR>/poster.html` 转入 **通道 A** 精修。
