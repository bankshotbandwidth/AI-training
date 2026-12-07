---
name: byd-poster-maker
description: 比亚迪集团桌面智能体办公海报制作 Skill。支持外部招聘、内部招聘（活水）、活动议程、商务邀请函、培训宣传、产品上线、安全合规、活动招募 8 大高频场景及长尾自定义海报。采用「一套共享底座 + 可插拔双视觉内核（Phase 1 纯前端平面构成引擎 + Phase 2 防御型生图视觉包）」架构，支持纯内网离线渲染、5 维 DOM/中文寡字硬检、多模态视觉终检与多轮锁版局部微调。
---

# 比亚迪集团办公海报制作 Skill（byd-poster-maker）

## 宿主内置工具占位符（集成上线前一键替换为真实工具名）
| 占位符 | 用途说明 | 对应内部模型 |
| :--- | :--- | :--- |
| **`{{TOOL_VLM_INSPECT}}`** | 多模态视觉质检工具（读取本地生成的海报 PNG 并按质检清单打分） | 内部 `Qwen-VL` |
| **`{{TOOL_IMAGE_GENERATE}}`** | 文生图工具（Phase 2 可选：仅用于生成无文字抽象 3D/材质主视觉底图） | 内部 `Qwen-Image 2.1` |

## 中台通用去部门化硬规则（面向全集团各事业部）
1. **严禁默认署名开发部门**：本 Skill 面向全集团各事业部、子品牌（如王朝、海洋、腾势、方程豹、仰望、弗迪、研究院、职能部门等）通用，**严禁在任何海报中默认写死「大数据管理部」「AI 研发中心」或硬编码「BYD 比亚迪集团」**。
   - `brand.brand_mark` 与 `brand.org_name` 必须严格提取自当前用户的输入/文档；用户未提及品牌或部门时保持为空（自动隐藏眉栏或仅显示用户要求的落款）。
2. **二维码严格可选（默认关闭）**：仅当用户**明确上传二维码图片**或**提供需转码的报名/投递链接**时才设置 `qrcode.enabled = true`；未提供时默认 `false`（自动切换无码底栏），绝不硬塞假二维码。
3. **模板库预览图说明**：`template_library/` 预览图中的部门文字与二维码仅为开发期排版示意，实际出图时全部按用户真实输入动态替换或隐藏。

## 适用触发场景
当用户要求制作、排版、修改或美化以下任意办公海报时激活本 Skill：
- **8 大标准场景**：外部招聘、内部招聘（内部活水）、活动议程、商务邀请函、培训宣传、产品上线、安全合规、活动招募；
- **长尾自定义场景**：任何其他办公宣发、战报喜报、行政通知、社团活动海报；
- **多轮修改请求**：对当前会话已生成海报提出改字、换色、增删二维码、增减议程/岗位、回滚上一版等微调需求。

---

## 核心执行流程（严格遵循 5 步闭环）

### 第一步：意图判别与会话路由
检查当前会话工作区 `workspace/<session_id>/poster_state.json` 是否已存在：
- **若已存在且用户提出局部修改**（如“把时间改成 15:00”“换比亚迪红”“去掉二维码”“回退上一版”）→ 直接跳至 **第五步（增量 Patch 微调）**，**严禁推翻重做版式或重抽底图**。
- **若为首次制作海报**：
  1. 读取 `template_library/manifest.json` 与 `references/copywriting-rules.md`；
  2. 识别对应场景 ID（`01_external_recruitment` ~ `08_event_recruitment`；若不属于 8 大场景则标记 `custom`）；
  3. 将用户原始文本/长文档浓缩提炼为符合字数预算的海报文案草稿；
  4. **二维码判定**：仅当用户明确提供了二维码图片或报名/投递链接时启用 `qrcode.enabled = true`，否则默认 `false`（走无二维码通栏落款版式）。
  5. **一轮确认 + 聊天框选版（Markdown 图片语法直出）**：
     - 若属于 8 大标准场景：在聊天框回复提炼好的文案草稿（若缺时间/地点/岗位等刚需项，一并精简追问），并**直接用标准 Markdown 图片语法输出该场景的 6 宫格选版卡**：
       ```markdown
       ![<场景名>选版速览](<SKILL_ROOT>/template_library/<scenario_id>/picker.png)
       ```
       提示用户：“请回复编号 **`1~6`** 选用速览卡风格（`1` 为纯前端高定版，`2~6` 对应精选底图），或直接指定 `assets/curated_heroes/manifest.json` 中该场景全部 **10 款离线精选底图**（含 `hero_06~hero_10` 浅色高质感扩展包），或回复 **`0` / 自定义风格描述** 让我为您自由定制设计。”
     - 若属于长尾 `custom` 场景或用户已明确说“不用模板，直接按 XXX 风格帮我设计”：直接进入分支 B。

---

### 第二步：双分支生成自包含 HTML（CSS 100% 内嵌）

#### 分支 A：参数化模板引擎（用户选定模板）
1. 组装标准 `poster_state.json` 写入 `workspace/<session_id>/poster_state.json`；
2. 若用户选择了 Phase 2 生图视觉风（`visual_kernel = "hybrid_ai_visual"`），直接查阅 `assets/curated_heroes/manifest.json`（内置 **8 大场景 × 10 种风格 = 80 张**离线精选无字底图，含大量浅色阳光/建筑/扁平插画/丝绸陶瓷高质感底图，按 `scenario` + `tone` 匹配）并按 `references/hybrid-ai-visual-spec.md` 以防御式视窗挂载（0 等待、100% 稳定）；
3. 执行参数化渲染与会话快照落盘：
   ```powershell
   python scripts/patch_poster.py init workspace/<session_id> workspace/<session_id>/poster_state.json --scale 2
   ```
   - 引擎自动完成：CSS 全内嵌、二维码 URL 离线转矢量 SVG 内联、多条目（如议程 > 5 条）自动切 `auto-long` 长图防截断。

#### 分支 B：高阶构图原型 / 乐高积木 / 3 方案择优（冲刺设计师级视觉上限）
1. **6 大高阶构图原型（打破单一模板感）**：针对追求大片感或差异化构图的需求，调用 `scripts/layout_archetypes.py <brief.json> workspace/<session_id>/poster.html --archetype <原型名>`，支持 6 种独立版式原型（均内置 `scripts/color_extractor.py` 离线底图取色与安全区显著性检测）：
   - `full_bleed_overlay`（整版出血大片压字，自动找画面留白区压大标题）
   - `editorial_magazine`（杂志编辑风，大图居中 + 顶部巨型标题）
   - `vertical_oriental`（新中式竖排诗意风 + 朱红印章）
   - `mega_number`（280px 巨型数字视觉锚点）
   - `diagonal_kinetic`（斜切动感赛事风）
   - `ceremonial_center`（细线双框居中仪式感画框）
2. **3 方案自动生成与择优（推荐重要宣发启用）**：调用 `python scripts/multi_variant.py <brief.json> workspace/<session_id>/variants` 一键并发出 3 套截然不同的构图方案并拼出 `variants_picker.png`；可调用 `{{TOOL_VLM_INSPECT}}` 两两比较自动择优交付，或直接用 Markdown 图片语法发给用户回复 `1 / 2 / 3` 拍板。
3. **多画幅与乐高积木拼装**：当用户指定非 `9:16` 画幅（`3:4` 社群卡、`16:9` 大屏欢迎页、`1:1` 方图、`2.35:1` 公众号头图）或包含复杂组合块（嘉宾头像墙、SVG 数据柱状图、双栏对比表、横向流程条、金句引用）时，遵循 `references/lego-blocks-spec.md`，组装 JSON 调用 `scripts/compose_blocks.py <spec.json> workspace/<session_id>/poster.html` 秒级拼装（支持 `auto_palette` 底图自动取色与 `footer_style` 四种底栏风格）；
4. **参考图风格迁徙**：若用户上传参考海报要求“照着这个风格做”，先用 `{{TOOL_VLM_INSPECT}}` 提取主辅色 Hex 与构图节奏作为 `theme_tokens`，再替换为用户业务内容；
5. **自由写码必读规范**：若需完全手写前端代码，先遵循 `references/pure-frontend-craft.md` 的两段式编码（先锁定 6 项 `Design Spec`，再输出 CSS 全内嵌、零外网 CDN、自动挂载 `assets/fonts/` 本地展示字体的 `poster.html`）；
6. **（Phase 2 可选增强）实时 AI 主视觉生成**：仅当开启 `visual_mode="ai_illustration"` 时，调用宿主内置工具 **`{{TOOL_IMAGE_GENERATE}}`** 生成 16:9 横版无字抽象 3D/材质主图，保存至 `workspace/<session_id>/assets/hero.jpg` 并通过**顶部光学羽化视窗或几何画框裁切**嵌入 HTML；若超时、失败或出图畸变，**立即自动降级回纯前端内核 A**。

---

### 第三步：纯内网离屏渲染与 5 维 DOM/中文寡字硬检（必跑）
对生成的 `poster.html` 运行本机渲染与 5 维硬检脚本：
```powershell
python scripts/render_and_inspect.py workspace/<session_id>/poster.html workspace/<session_id>/poster_v1.png --scale 2 --auto-long
```
解析返回的 JSON 报告：
- 若 `externalUrlsBlocked` 非空 → 立即删除外网链接并替换为本地内嵌代码/资产；
- 若出现 `BROKEN_IMAGE`、`TEXT_COLLISION`、`OUT_OF_BOUNDS_HORIZONTAL`、`CANVAS_VERTICAL_OVERFLOW` → 立即精准修复对应 DOM/CSS 并重跑；
- 若出现 `CHINESE_ORPHAN_WRAP`（中文标题末行单字寡行折行）→ 将对应标题字号下调 `4px~8px` 或精简 1~2 字消除寡字后重跑。

---

### 第四步：多模态视觉终检（调用 `{{TOOL_VLM_INSPECT}}`，`Max Retry <= 2`）
DOM 硬检全绿后，调用宿主内置多模态工具 **`{{TOOL_VLM_INSPECT}}`** 审视 `workspace/<session_id>/poster_vN.png`，按以下 4 项红线逐一核查（纯改 2 个字的 `PATCH_TEXT` 且 DOM 硬检全绿时可跳过以实现秒出）：
1. **对比度可读性**：是否存在浅底浅字、深底暗字或底图花哨遮挡正文；
2. **排版均衡与寡字**：是否有标题/卡片末行单字掉行、文字挤压碰撞或异常留白；
3. **文案完整性**：是否有未替换占位符（如 `{{title}}`、`Lorem ipsum`）或畸形假 Logo；
4. **底图质量熔断**（仅 Phase 2）：若 AI 底图存在明显畸变伪影且调高遮罩仍影响观感，立即弃用底图降级回纯前端内核 A。

- 若存在缺陷且当前重试次数 `< 2`：精准修补 CSS/遮罩后重跑第三步渲染与复检；达到 2 次上限时择优交付。
- 终检通过后，在聊天框**直接使用 Markdown 图片语法**展示最终高清成品图：
  ```markdown
  ![成品海报](<绝对路径>/workspace/<session_id>/poster_vN.png)
  ```
  并附一句提示：“如需微调文字、换色、增删二维码或回退版本，直接回复告诉我即可秒级重出。”

---

### 第五步：多轮无损增量微调（Patch Engine）
用户对已交付海报提出修改时，严禁重写整个项目，按意图调用 `scripts/patch_poster.py` 秒级重出：
- **改文案/改时间/改议程**：
  `python scripts/patch_poster.py patch-text workspace/<session_id> --set content.title="新标题" --set content.list_items[0].time="14:30-15:00"`
- **改配色/套用比亚迪及各子品牌官方 VI（纯增量、默认不接管）**：
  `python scripts/patch_poster.py patch-style workspace/<session_id> --preset byd_swiss_red` 或 `--accent "#D61F2C"`；若用户明确要求套用集团/子品牌官方标准色或高清矢量 Logo，可追加 `--brand <byd|denza|yangwang|fangchengbao|findreams|dynasty|ocean>` 与 `--brand-logo`（`--no-brand-logo` 可随时切回纯文字）
- **增加或移除二维码**：
  `python scripts/patch_poster.py patch-qr workspace/<session_id> --enable --url "https://..." --caption "扫码报名"` 或 `--disable`
- **回滚历史版本**：
  `python scripts/patch_poster.py rollback workspace/<session_id> --rev 1`
- 若为自由写码分支（无结构化 state），直接对 `workspace/<session_id>/poster.html` 做精准局部编辑后重跑 `render_and_inspect.py`。
