---
name: byd-poster-maker-v3
license: Proprietary
description: 企业海报、通知、培训、招聘、议程、活动、数据图表。按原文和附件自动套版或模块组合，支持自由画布、选版、复核与局部改稿。V4 候选沿用 v3 安装名。
---

# 企业办公海报

全程离线，HTML 禁外链。只用用户事实，保留题名、活动类型、标点、人名职务、时间地点、紧迫性、对象、费用、机构、数据和单位。长文先提炼确认。材料清单不代表现场提供。不添加口号、英文、角标、星期、报告期、职责或规则。品牌 VI 须明确要求。二维码只用原码或真实链接，用途只写一次。附件只当素材。

## 1 选型和事实

极模糊一次问清。首次运行 `python3 "<SKILL_ROOT>/scripts/canvas_tools.py" prepare picker --session "<SESSION_DIR>"`，展示 recipes_sheet.jpg 和 palettes_sheet.jpg，按素材推荐一组并等确认。仅改稿或指定上传底图、参考稿直接仿作可免。05 议程和 07 招聘支持适配的固定版，其他为风格参考，说明实际构图按内容调整。要求严格锁版时先核容量，不可静默换版。

排版前按原文冻结会话 facts.json，宿主已冻结则直接用。例如 `{"required_groups":[{"id":"s1","keep":["14:00","致辞"],"exact":true}],"required_text":["主题"],"required_assets":["照片.jpg"],"aspect":"3:4","allow_long":false}`。仅列必保项，冲突先问，不从成品反推。实物或上传原码在 asset_labels 按附件路径配 {"id":"a1","kind":"item","label":"物品原名"}，码用 kind="qr" 和原用途。网址码用原文 facts.txt 的自动提取或宿主冻结。人像保留原附件，不给人物照片编图签。

确认后调用同一工具 `prepare assets --session "<SESSION_DIR>" --recipe <两位编号> --mood <两位编号> --scenario <目录> --aspect <比例>`。每张照片 --sample 一次，码除外。--subject 指物象，--exclude 排除，--hero 指图。色彩默认 hybrid，点选 locked，随图 photo，指定色 --custom-color。看缩略图，优先用户附件、subject_matches、图表，再用图库背景。特定实景要原图。默认 9:16，简短稿或少量指标 3:4，另支持 16:9、1:1、2.35:1，用户指定优先。画幅不印，固定稿不扩高。

## 2 常规单稿优先受控排版

宿主提供 submit_layout 时直接传完整业务字段，不写 HTML。独立脚本写会话 brief.json，例：
```json
{"recipe":"07","mood":"02","aspect":"9:16","title":"春季招聘","items":["产品助理","交互设计师"],"details":["杭州"],"hero":"sc01_08.jpg"}
```
例中内容、图片不沿用。独立脚本才写 recipe、mood、aspect、可选 color_mode（点选色板用 locked）、严格锁版 lock=true 和原始 qr 网址。hero 仅填准备好的图库文件名。无附件和图表时选一张切题底图。网址码可用含原网址及二维码要求的 facts.txt 原文，目录同时有 facts.json 时优先 JSON。执行：
```bash
python3 "<SKILL_ROOT>/scripts/poster_layout.py" "<SESSION_DIR>" --stage 1 0
```

- title 原题，tag 原有活动类型或副题，person 姓名，role 职务。items 是岗位、要点等字符串数组，details 是日期、地点、对象、费用、机构、联系方式等短字符串数组。已冻结的议程、附件、实物图签、上传码不用重复填写。仅网址码另给 qr_label。无内容的字段省略。不要作图时补写标签。
- 05/07 兼容的 9:16 单图稿由程序填范本，其他自动组合。人像优先完整照片或透明原件。去底失败保留原图。多图要逐一核图签。遇字段错误合并改正，溢出仅试 compact=true。超容量、人物对应不清或锁版不兼容时先说明原因，确认换版、拆稿或人工复核，不删信息、不强转自由画布。
- 宿主图表先调用 chart，程序自动排入。独立脚本按冻结的 bar_values 和 progress_values 制图。独立进度环用 kpi，一次传全部原始小数；排名和部分占比用 bar，构成用 donut 并区分 share 和 count，多维同口径用 radar。保留单位、期间、项数，不把数量改百分比，不给纯文字造数。

## 3 特殊需求

- 指定仿作、定制构图、品牌、复杂多主体或非标准图表走自由画布。参考稿用 read_image 看构图、palette 取色，不抄文案和标识。按需读 recipe.html。主图可用 gen-hero、text2img-drawer 无字图，失败说明并回退图库。破框用 portrait-cutout 并核 cutout_applied。Logo 用 brand。图表用 chart --type，原样嵌入 SVG 或 embed。
- 写静态 draft_v1.html，引用 fonts.css、palette.css，根 .poster-canvas，按实际素材标 data-tone。宽1080时标签≥24px、正文日期≥32px、姓名≥44px、h1≥76px。标题按意群断行，避免孤字。一个视觉中心，人物保留头顶，姓名贴图。必显图用 img，object-fit 为 cover 或 contain，实物露全。每组议程同一父元素 data-fact-group，每个图签同组 data-asset-group。核对留白、左右关系及字体对比。用 submit_draft 或 `python3 "<SKILL_ROOT>/scripts/render_and_inspect.py" "<SESSION_DIR>/draft_v1.html" "<SESSION_DIR>/candidate_1.png" --scale 2 --jpg --facts "<SESSION_DIR>/facts.json" --stage 1 0`。
- 仅明确要求 2×3 选版、常规 9:16、≤4条且无讲师或奖品附图时，运行 `python3 "<SKILL_ROOT>/scripts/multi_variant.py" "<SESSION_DIR>/brief.json" "<SESSION_DIR>/variants" --hero-rows 2`。一批预览，记录实际次数，不足如实说。选定后给 brief 加入冻结 facts，调用 `python3 "<SKILL_ROOT>/scripts/patch_poster.py" init "<SESSION_DIR>" "<brief_path>" --scale 2`。此路径已本地发布，仍需复核后再登记给用户。

## 4 验收与交付

每请求最多渲染3次、用 read_image 看成品2次。按原文核 facts、renderedText、issues、图表、照片、裁切、遮挡、空段和重复。硬错禁止交付，读图不可用如实告知，未看不得称已检。照片存疑请人工确认。预留25秒发布，480秒停止报状态。

通过才 deliver。独立单稿用 `python3 "<SKILL_ROOT>/scripts/render_and_inspect.py" publish "<SESSION_DIR>/candidate_v1.json"`，用本次实际 record。只交付 delivery.json 本轮 exports 指定且摘要匹配的高清 PNG 与群发 JPG，禁止展示 candidate、内部别名或扫描整个目录。报真实像素及一行微调建议。本地发布不代表外部登记，上传失败只补登记。

改稿从上次发布版本出发，只改指定内容，同步修订事实、素材和色源，保留原始附件。受控稿更新 brief，重用相同选型。--stage 两个整数分别为全新尝试号与上次已发布版本，首轮基版为0。失败不覆盖已发布稿。
