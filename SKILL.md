---
name: byd-poster-maker-v3
license: Proprietary
description: 企业海报制作，支持自由 HTML 画布、离线精确图表、多方案选版、视觉复核和局部改稿。V4 候选沿用 v3 安装名。
---

# 企业办公海报

全程离线，HTML 禁外链。只排用户的事实和标题，保留活动类型、标点、姓名职务、时间地点、紧迫性、对象、费用、机构、数据和单位。长文提炼后确认。材料清单不代表现场提供。去掉无来源的口号、英文、角标、报告期、星期、职责、规则和口径。品牌 VI 须明确要求。二维码仅用原码或真实链接，用途只写一次。

## 自由画布 A

极模糊先一次问清。首次用 `python3 "<SKILL_ROOT>/scripts/canvas_tools.py" prepare picker --session "<SESSION_DIR>"`，展示 recipes_sheet.jpg 和 palettes_sheet.jpg，按主题与素材推荐一组，等确认。仅改稿或指定上传底图、参考稿直接仿作可免。参考图用 read_image 看构图、palette 取色，不抄文案品牌。

排版前从原文冻结会话 facts.json，如 `{"required_groups":[{"id":"s1","keep":["14:00","致辞"],"exact":true}],"required_text":["主题"],"required_assets":["照片.jpg"],"aspect":"3:4","allow_long":false}`。仅列必保项，短原文可用 facts.txt，冲突先问。每条议程或场次把时间和内容放在同一行，只在共同父元素标 data-fact-group="s1"，共享时间标 data-fact-shared="s1 s2"。不补说明，不从成品反推事实。宿主已冻结则直接用。

**看素材再构图**。确认后用同一工具 `prepare assets --session "<SESSION_DIR>" --recipe <id> --mood <id> --scenario <目录> --aspect <比例>`。--subject 指定物象，--exclude 排除，--hero 指图，每张照片 --sample 一次（不含码），可选 --zone、--lines、--no-frame。--color-mode 默认 hybrid，主动点选 locked，随图 photo，指定色值加 --custom-color。用 fonts.css 和 palette.css（已含可覆盖的画幅、字色、正文和 h1 默认值），根标 data-tone="实际入画图的id"，自配或指定色省略。按需读 recipe.html，不套坐标。

- 先找一张能讲清主题的图。优先原附件、subject_matches 或图表。没有才用图库背景、`gen-hero "<out.png>" --style aurora_silk --mood <id> --aspect <比例>`。特定实景须用户提供。定制无字图可用 text2img-drawer，失败回退并说明，可用 clean-image。禁手绘假主图。网址用 --qr 或 qrcode，破框用 portrait-cutout，Logo 用 brand。
- 先看缩略图和 directions。沿图中轮廓或透视线安放标题，忙处把字移至图外。只留一个视觉中心，题名、机构和每张图各出现一次。短稿让主图、标题二者之一占半幅。用相邻层级的字重、疏密和体量差建立节奏，别给每块都画边框。留白要带出视线，主信息不散在四角。长稿先扣边距、文字和码，再按原图比例分图高。别用 auto 把末栏推到底、等大空卡片或深色通栏填空。
- 人像保留头顶，姓名贴图。必显图用 img，object-fit 为 cover 或 contain。实物露全、图签贴图，原码和用途同组，按 asset_labels 标 data-asset-group="对应id"，费用另列。日期地点标 data-role="date"/"venue"。小标题紧跟正文，岗位等权。只用图上净区叠字，小字用实底。
- 精确作图用 `chart --type kpi --data '<数组>' -o chart.svg`。独立进度环一次传全部 label、value，保留小数，单位另传。排名和部分占比用 bar，多维同口径用 radar，donut 占比用 --mode share、计数用 --mode count。按 --mood 和 --accent 配色。核类型、项数、源值，缺值先问。原样嵌入 embed 或 SVG，不手绘或重复数值。纯文字不造数，金额不改百分比。单图放大为主视觉，双图上下排，图宽≥820px，期间和单位贴结果。

**写自包含 HTML/CSS**。草稿 draft_v1.html，根 .poster-canvas。默认 9:16（1080×1920），两三项或简短图表 3:4（1080×1440）。支持 16:9、1:1、2.35:1。用户指定优先，比例不印，竖图仅明确允许才扩高。宽1080时标签≥24px、正文日期≥32px、姓名≥44px、h1≥76px。标题按意群断行，姓名和双字词不拆。人文试 --font-art-serif，动感用仅限标题的 --font-display，数据用粗黑。正文 --font-sans，字距 .04em。--ink 为主，--detail 点睛。用 --footer-bg/--footer-fg、--on-badge、--accent-text 配对色。短标标 data-slot="brand_mark"/"org_name"/"kicker"，合法重复加 data-allow-dup="true"。

**验收交付**。装入字体、色板和素材，宿主自动装配时只写排版与 embed。
```bash
python3 "<SKILL_ROOT>/scripts/render_and_inspect.py" "<SESSION_DIR>/draft_v1.html" "<SESSION_DIR>/candidate_1.png" --scale 2 --jpg --facts "<SESSION_DIR>/facts.json" --stage 1 0
```
核 facts、renderedText、issues，样式小修在原样式后追加覆盖，不重写正文。硬错一次合改，不删事实、不缩字、不改比例。每请求最多渲染 3 次、用 read_image 看成品 2 次。看焦点、对比、遮挡、裁切、空段和重复。若有 balanceHint，先查空的 1fr 行或自动外边距，余量交给主图，轻微建议不重绘。读图不可用如实降级，未看不得称已检。硬检失败报缺项，禁止交付。通过即登记，独立脚本用 `python3 "<SKILL_ROOT>/scripts/render_and_inspect.py" publish "<SESSION_DIR>/candidate_v1.json"`。按 delivery.json 对应版本交付 poster_final.png 和 poster_final_share.jpg，报真实 pngWidth × pngHeight 与一行微调建议。登记失败只补登记。

改稿从上次发布版递增 draft_vN.html，只改用户指定项，同步来源、色源和关联图表，保留原图原数。回滚恢复整版。预留至少25秒发布，240秒无稿停止探索，300秒简化，360秒只修必要项，420秒只查验或发布，480秒停止并报状态。

## 快车道 B

仅常规 9:16、条目≤4、无讲师或奖品附图且用户要 2×3 选版时启用。每任务一批预览，实际计数，成稿仍限三渲两读。运行 `python3 "<SKILL_ROOT>/scripts/multi_variant.py" "<SESSION_DIR>/brief.json" "<SESSION_DIR>/variants" --hero-rows 2`。仅展示 variants，数量不足如实说，无合格转 A。选定后用 `python3 "<SKILL_ROOT>/scripts/patch_poster.py" init "<SESSION_DIR>" "<brief_path>" --scale 2`，复杂修改读 poster.html 转 A。
