# 比亚迪集团桌面智能体 · 海报制作 Skill 技术架构与开发设计文档

> **文档版本**：V1.0（开发评审版）  
> **适用团队**：比亚迪集团 · 大数据管理部 · AI 部门  
> **核心架构**：一套共享底座（80% 复用） + 可插拔双视觉内核（Phase 1 纯前端高定版 → Phase 2 防御型生图视觉包）  
> **运行环境**：员工本地桌面智能体客户端（Windows/Mac）｜ 纯企业内网隔离环境 ｜ 聊天框图片交付模式  

---

## 一、 建设目标与约束边界

### 1.1 业务范围
面向集团全员日常办公，一期重点覆盖 **8 大高频办公场景**：
`外部招聘`、`内部招聘（内部活水）`、`活动议程`、`商务邀请函`、`培训宣传`、`产品上线`、`安全合规`、`活动招募`，并支持长尾自定义场景的自由前端编码出图。

### 1.2 核心运行约束与底座配置
| 维度 | 现状约束 | 架构应对策略 |
| :--- | :--- | :--- |
| **运行载体** | 本地桌面智能体客户端（类 WorkBuddy / Codex） | Skill 以本地自包含目录运行，直接调用本机 Python 脚本与系统浏览器内核 |
| **网络环境** | 大部分为纯内网隔离环境 | **100% 离线自包含**：CSS 全内嵌、二维码零依赖纯 Python 生成、拦截一切外网 CDN/字体请求 |
| **交互形态** | 仅支持聊天框文字 + 图片收发（无可视化画布） | 聊天框发**编号速览拼图**选版 + 本地 `poster_state.json` 持久化实现多轮无损微调 |
| **代码与文案模型** | `DeepSeek V4.1 Flash 1017`（轻量高速） | 采用**两段式受控编码（Design Spec → HTML）** + 离线设计规范约束，发挥速度优势并保审美下限 |
| **多模态质检模型** | 内部 `Qwen-VL` | 与本机 **DOM 几何硬检**组成双层质检，严格限次 `Max Retry = 2` 防死循环 |
| **文生图模型** | 内部 `Qwen-Image 2.1`（效果可能存在波动） | **Phase 1 零依赖上线**；Phase 2 作为可插拔视觉内核挂载，通过离线精选 + 局部视窗 + 熔断回退控风险 |

### 1.3 两阶段工程演进策略
1. **第一阶段（Phase 1 · 纯前端高定版上线）**：
   - 打通完整共享底座（意图追问、文案精炼、模板/自由双分支、状态持久化微调、本机 Edge/Chrome 渲染、DOM 硬检 + `Qwen-VL` 软检）与 **视觉内核 A（Pure-Frontend Graphic Kernel）**。
   - 零外部生图依赖、内网秒级出图，率先立住“大厂高级感、绝不乱码、改字秒出”的口碑。
2. **第二阶段（Phase 2 · 生图视觉包可插拔挂载）**：
   - 底座代码 **0 重写**，仅扩展 **视觉内核 B（Hybrid AI-Visual Kernel）**：先通过开发期离线抽卡精选底图合入模板库（线上 100% 良率、0 生图耗时）；再开放自由分支 `visual_mode="ai_illustration"` 可选增强开关，调实时 `Qwen-Image 2.1` 失败或质检不达标时自动无感降级回内核 A。

---

## 二、 总体系统架构与交互状态机

### 2.1 “一套底座，可插拔双视觉内核”分层架构

```mermaid
flowchart TD
    U["集团员工输入 (一句话 / 长文档 / 参考图 / 修改指令)"] --> R["1. 意图识别与状态路由层 (SKILL.md)"]
    R -->|首次制作| Q["2. 需求追问与海报文案精炼器 (DeepSeek V4.1 Flash)"]
    R -->|多轮微调| P["增量 Patch 引擎 (读取 poster_state.json)"]

    Q --> PICK["聊天框发送: 文案草稿 + 场景 picker.png 选版图"]
    PICK --> DEC{"用户确认决策"}

    DEC -->|选择模板编号 1~N| L1["L1 参数化模板渲染引擎 (JSON -> Self-Contained HTML)"]
    DEC -->|选择 0 或自定义风格| L2["L2/L3 受控自由写码引擎 (Design Spec -> HTML)"]

    subgraph KERNELS ["可插拔双视觉内核 (Visual Kernel Interface)"]
        KA["内核 A (Phase 1 默认): 纯前端平面构成引擎\n(瑞士网格 / Bento / 噪点 / 弥散光 / 参数化SVG)"]
        KB["内核 B (Phase 2 插件): 防御型生图协同引擎\n(预烘焙底图 / 受控 Qwen-Image 2.1 + 视窗羽化)"]
    end

    L1 --> KA
    L1 -.->|Phase 2 挂载| KB
    L2 --> KA
    L2 -.->|Phase 2 visual_mode=ai_illustration| KB
    KB -.->|生图失败或质量熔断自动回退| KA

    KA --> HTML["生成自包含 poster.html + 落盘 poster_state.json"]
    KB --> HTML
    P --> HTML

    HTML --> REND["3. 本机离屏渲染 (Edge/Chrome @2x) + JS DOM 几何硬检"]
    REND -->|溢出/碰撞/寡字/破图: 自动缩字或局部修DOM| HTML
    REND -->|DOM 硬检通过| VLM["4. Qwen-VL 多模态视觉终检 (Max Retry <= 2)"]
    VLM -->|对比度/美观度不达标| HTML
    VLM -->|终检通过| OUT["5. 聊天框交付高清 PNG (2160x3840)"]
```

### 2.2 端到端多轮交互时序（首次出图 + 秒级局部微调）

```mermaid
sequenceDiagram
    actor User as 集团同事 (聊天框)
    participant Agent as 桌面智能体 (DeepSeek V4.1 Flash)
    participant Local as 本地工具脚本 (Render / QR / DOM Check)
    participant VLM as 内部 Qwen-VL

    User->>Agent: 发送需求/会议文档 ("帮我做一张周五培训海报")
    Agent->>Agent: 识别场景=培训宣传，提炼海报短文案，检查缺项
    Agent->>User: 回复文案草稿(追问缺失时间/地点) + 发送 picker.png 选版图
    User->>Agent: "用 1 号模板，时间改成 14:30，不需要二维码"
    Agent->>Local: 写入 poster_state.json (qrcode=null) + 生成自包含 poster.html
    Local->>Local: 无头 Edge 渲染 @2x PNG + DOM 溢出/碰撞/寡字硬检 (<1.5s)
    Local->>VLM: 仅首次或大幅改版送 Qwen-VL 复检 (对比度/版面平衡)
    VLM-->>Agent: PASS
    Agent->>User: 聊天框发送高清成品海报 PNG
    User->>Agent: "把主标题改成《AI 办公提效实战营》"
    Agent->>Local: 走 PATCH_TEXT 分支 (锁死版式与底图，仅替换标题文本)
    Local->>Local: 本地重渲染 + DOM 硬检 (<1.5s，跳过生图与重排版)
    Agent->>User: 秒级返回更新后的高清海报 PNG
```

---

## 三、 共享底座详细设计（Phase 1 & Phase 2 100% 复用）

### 3.1 工程目录规范（衔接现有资产库）
```text
poster-maker-skill/
├── SKILL.md                         # 核心 Agent 路由、追问、选版与质检 SOP
├── docs/
│   └── ARCHITECTURE_DESIGN.md       # 本技术架构与开发设计文档
├── references/
│   ├── copywriting-rules.md         # 8大场景海报级短文案提炼规范与字数上限
│   ├── pure-frontend-craft.md       # 内核 A：融合顶尖前端 Skill 的平面构成法则与 Anti-Slop 黑名单
│   └── hybrid-ai-visual-spec.md     # 内核 B (Phase 2)：受控生图 Prompt 配方与防御式视窗规范
├── template_library/                # 已沉淀的 8大场景 × 16套自包含模板资产库
│   ├── manifest.json                # 场景、模板 ID、轨道类型、二维码槽位全局索引
│   ├── 01_external_recruitment/
│   │   ├── picker.png               # 聊天框选版双图速览卡
│   │   ├── tpl_a_swiss_editorial/   # template.html (CSS全内嵌) + schema.json + preview.png + assets/
│   │   └── tpl_b_arch_hero/         # Phase 2 生图协同模板包
│   └── ... (02 ~ 08 其余 7 大场景)
├── scripts/
│   ├── render_template.py           # JSON State -> 自包含 HTML 参数化模板渲染器
│   ├── patch_poster.py              # 多轮微调状态机（锁底图/锁结构局部更新）
│   ├── make_qrcode.py               # 零外部依赖纯 Python 离线矢量 SVG 二维码生成（已实现）
│   └── render_and_inspect.py        # 本机 Edge/Chrome @2x 渲染 + DOM/寡字硬检（升级版）
└── workspace/                       # 运行时会话工作区（按 session_id 隔离）
    └── <session_id>/
        ├── poster_state.json        # 当前海报完整状态（支持无损微调与回滚）
        ├── poster.html              # 当前自包含渲染源码
        ├── assets/                  # 当前海报用到的二维码/用户上传图/锁定底图
        └── poster_v1.png            # 历史版本成品图
```

### 3.2 需求理解、一次性追问与“可选二维码”规则
1. **场景映射**：将用户输入映射至 `manifest.json` 的 8 大场景 ID；若不属于 8 大场景（如“食堂菜谱公示”“羽毛球赛战报”），直接标记 `scenario_id="custom"` 进入自由写码分支。
2. **一次性精简追问（最多 1 轮，绝不连环审问）**：
   - 当用户提供完整文档/通知时，**直接提取不追问**，整理出海报文案草稿并附 `picker.png` 请用户确认。
   - 仅当缺失关键刚需信息（如活动海报缺时间/地点、招聘海报缺岗位名或投递方式）时，与选版图**合并在同一轮回复中一次性询问**。
3. **二维码严格作为 Optional Slot（可选槽位）**：
   - 仅当用户**明确上传二维码图片**或**提供报名/投递链接**时，设置 `qrcode.enabled = true`（若给链接，自动调 `make_qrcode.py` 离线转 SVG）。
   - 若用户未提供，默认 `qrcode.enabled = false`，模板自动渲染**无二维码通栏落款/热线/指引底栏**，严禁生成假二维码或留空框。

### 3.3 会话级状态持久化协议（`poster_state.json`）
每次生成海报必须落盘如下标准 JSON，作为模板渲染、多轮微调与双视觉内核解耦的唯一事实源（Single Source of Truth）：

```json
{
  "version": "1.0",
  "session_id": "20261206_1430_abc",
  "mode": "template",
  "scenario_id": "03_event_agenda",
  "template_id": "tpl_a_dark_timeline",
  "visual_kernel": "pure_frontend",
  "canvas": {
    "width": 1080,
    "height_mode": "fixed_9_16"
  },
  "brand": {
    "org_name": "BYD 比亚迪集团 · 大数据管理部 AI中心",
    "badge": "TECH TRAINING // VOL.14"
  },
  "content": {
    "kicker": "AI AGENT WORKFLOW & SKILL WORKSHOP",
    "title": "桌面智能体全员实战培训沙龙",
    "subtitle": "从零掌握办公自动化核心技巧与部门专属 Skill 快速构建",
    "meta_items": [
      { "label": "DATE & TIME", "value": "12月18日 (周五)", "sub": "14:00 — 17:30" },
      { "label": "OFFLINE VENUE", "value": "坪山总部 · 六角大楼", "sub": "3F 第一国际报告厅" },
      { "label": "ONLINE LIVE", "value": "企微会议同步直播", "sub": "会议号：892-401-668" }
    ],
    "list_items": [
      { "time": "14:00 - 14:25", "title": "开场致辞：集团 AI 办公提效战略演进", "meta": "林致远 ｜ 大数据管理部总监" }
    ]
  },
  "qrcode": {
    "enabled": false,
    "source_type": "none",
    "value": "",
    "caption": ""
  },
  "visual_assets": {
    "hero_locked": false,
    "hero_path": null,
    "theme_tokens": {
      "accent": "#00E5FF",
      "bg_primary": "#070A12"
    }
  },
  "render_history": [
    { "rev": 1, "png": "poster_v1.png", "dom_issues": 0, "vlm_pass": true }
  ]
}
```

### 3.4 多轮微调状态机（Patch 分流规则）
当会话工作区已存在 `poster_state.json` 且用户提出修改意见时，Agent 必须先判别修改意图并走最小代价路径：

| 意图类别 | 典型用户指令 | 执行路径 | 耗时 |
| :--- | :--- | :--- | :--- |
| **`PATCH_TEXT`** | “把时间改成 15:00”“删掉第三条要求” | 仅更新 `poster_state.json` 对应文本（或精准 Patch `poster.html`），**锁死版式与底图**，跳过生图与重排版 | ~1.5s |
| **`PATCH_QR_OR_IMG`** | “加上我发的报名二维码”“去掉底部二维码” | 切换 `qrcode.enabled` 或替换 `./assets/qr.png`，本地重渲染 | ~1.5s |
| **`PATCH_STYLE`** | “主色换成比亚迪红”“标题字放大一点” | 仅修改 `theme_tokens` / 局部 CSS 变量，保持文案与底图不变 | ~1.5s |
| **`SWITCH_TEMPLATE`** | “换 2 号模板试试” | 保留 `content` 不变，切换 `template_id` 重新注入渲染 | ~2s |
| **`REGEN_VISUAL`** | “底图不好看，换一张更科技感的” | （Phase 2）仅重调视觉内核 B 更新 `hero.jpg`，文案与排版不动 | ~10s |

### 3.5 离线渲染与双层质检闭环（升级版）
1. **本机零膨胀渲染**：[render_and_inspect.py](file:///d:/04_个人/海报制作skill/scripts/render_and_inspect.py) 自动探测 Windows/Mac 本机自带的 `msedge.exe` / `chrome.exe`，通过 Playwright/CDP 挂载 `deviceScaleFactor=2` 导出 `2160px` 超清 PNG；同时启用路由拦截 `abort()` 一切 `http://` / `https://` 外网请求，确保内网离线 100% 一致。
2. **第一层：DOM 几何 + 中文排印硬检（<50ms，0 Token）**
   在已有破图、画布纵向溢出、水平越界、文本碰撞 4 项检测基础上，**新增我们在样板实测中验证的 2 项高价值硬检**：
   - **中文标题/卡片末行寡字检测（Orphan Wrap Check）**：通过 `Range.getClientRects()` 检测标题与核心短句折行后，末行是否仅剩 `1~2` 个孤立汉字/标点；若命中，自动将容器字号阶梯微调 `-4% ~ -8%` 或报告具体选择器修复。
   - **动态画布模式切换**：当 `list_items` 超过模板单屏容量（如议程 > 6 条、岗位 > 4 个）时，自动将画布由 `fixed-9-16` 切换为 `auto-long`（定宽 `1080px` 自适应高度长图），从根源杜绝文字截断。
3. **第二层：`Qwen-VL` 多模态视觉终检（调用宿主内置工具 `{{TOOL_VLM_INSPECT}}`，限次 `Max Retry = 2`）**
   - 仅在首次出图、切换模板、自由写码或更换底图后触发（纯改 2 个字的 `PATCH_TEXT` 若 DOM 硬检全绿可跳过以实现秒出）。
   - 直接调用桌面智能体宿主内置的 **`{{TOOL_VLM_INSPECT}}`** 工具检查可读性、寡字、占位符与底图伪影，连续修复 2 次仍未满分时择优输出，严禁陷入无限循环。

---

## 四、 视觉内核 A：纯前端平面构成引擎（Phase 1 核心交付）

### 4.1 模板分支（L1）：参数化 HTML 引擎 + 比亚迪主题换肤
- 直接承接已验证的 8 大场景纯前端自包含模板（`tpl_a_*`），改造为支持 **条件块（`qrcode` 显隐）+ 列表循环（1~N 条岗位/议程自动适配）+ CSS 变量换肤** 的标准模板。
- 内置 **4 套比亚迪品牌主题变量包**：
  - `byd_swiss_red`：暖白特种纸 `#F3F1EC` + 碳黑 `#111315` + 比亚迪先锋红 `#D61F2C`
  - `byd_tech_dark`：曜石暗黑 `#070A12` + 科技蓝 `#0052D9` + 智算青 `#00E5FF`
  - `byd_security_amber`：工业深海蓝 `#0B1320` + 警示琥珀黄 `#FFB800` + 红线红 `#EF4444`
  - `byd_ceremony_gold`：玄黑暖调 `#0E0D0B` + 香槟鎏金 `#E5C384` + 象牙白 `#F5EFE6`

### 4.2 自由分支（L2/L3）：适配 `DeepSeek V4.1 Flash` 的两段式受控编码
当用户不选模板或属于长尾场景时，在 `references/pure-frontend-craft.md` 中对 `DeepSeek V4.1 Flash` 施加以下强约束：
1. **两段式生成**：先输出极简 `Design Spec`（锁定 4 大平面流派之一、主辅色 Hex、视觉锚点、字号阶梯、是否需要二维码），再输出 CSS 全部内嵌的完整 `poster.html`。
2. **优先骨架派生（L2）**：若需求与 8 大场景之一结构接近（如“4 嘉宾圆桌议程”），先加载最接近的内置模板 HTML 作为 Few-shot 骨架只改局部 DOM，而非从零瞎写。
3. **纯代码五大质感武器**：强制组合使用 SVG `feTurbulence` 纸张噪点层、出血巨型描边水印（`.bleed-watermark`）、多层偏心径向弥散光、精密 `1px` 网格线与十字裁切准星、参数化几何 SVG 主图。
4. **Anti-Slop 黑名单**：明令禁止默认 `#667eea → #764ba2` 紫蓝渐变、禁止全篇墓碑式居中堆叠、禁止用 SVG 手绘具象人物/手势/车辆/公司 Logo、禁止引入任何外网 CDN。

---

## 五、 视觉内核 B：防御型生图协同引擎（Phase 2 可插拔扩展）

### 5.1 插件契约设计（与底座完全解耦）
Phase 2 无需改动渲染器、状态机、选版交互和质检流水线，仅需注册 `visual_kernel = "hybrid_ai_visual"` 实现统一接口：
- **输入**：`scenario_id`、`theme_summary`、`layout_slot`（`top_feather` 或 `framed_cutout`）、`palette_hint`
- **输出**：`{ "hero_path": "./assets/hero.jpg", "mask_css": "...", "fallback_used": false }`

### 5.2 针对内部 `Qwen-Image 2.1` 效果波动的四重工程防御
1. **模板分支：开发期离线抽卡精选（Phase 2.1）**
   - 直接将已沉淀的 8 套 `tpl_b_*` 生图协同模板及精选底图（后续可用 `Qwen-Image 2.1` 批量离线抽卡扩充）纳入 `template_library/manifest.json`。线上套模板时 0 实时生图耗时、良率 100%。
2. **防御式视窗构图（杜绝全屏底图干扰文字）**
   - **顶部光学羽化视窗（Top Feathered Stage）**：AI 底图仅占顶部 `35%~42%` 视窗，经多段 `linear-gradient` 无缝融底，下半屏文字区保持 100% 干净可控。
   - **几何画框裁切（Framed Cutout）**：将底图装入独立圆角画框容器，即便模型未按要求留白，也绝不污染上下文字。
3. **自由分支受控生图 Prompt 改写（Phase 2.2）**
   - 开启 `visual_mode="ai_illustration"` 时，将用户中文需求自动转译为**抽象 3D 玻璃/金属几何、建筑光影、流光丝绸、微距材质**等高良率题材，强锁 `no text, no letters, no logos, no human faces`，并在 CSS 层叠品牌色调统一滤镜。
4. **`Qwen-VL` 熔断自动降级（Guaranteed Floor）**
   - 若 `Qwen-Image 2.1` 接口超时/报错，或 `Qwen-VL` 判定生成的底图存在明显畸变/严重脏色，**自动触发降级回调**：移除 `hero.jpg`，切换为视觉内核 A 的纯 CSS 弥散光 + 参数化 SVG 背景重渲染交付，确保永远不向集团员工输出残次图。

---

## 六、 比亚迪品牌合规与企业安全红线

1. **字体版权 100% 合规**：本地资产包内置免费商用开源字体（思源黑体、思源宋体、阿里巴巴普惠体、得意黑 `.woff2`），并配置安全的系统字体回退栈，彻底杜绝对外招聘/公众号发布引发商业字体侵权。
2. **品牌 Logo 资产严格隔离**：严禁大模型使用 SVG 臆造或重绘比亚迪 Logo；预留 `assets/brand/byd-vi-dark.svg` 与 `byd-vi-light.svg` 官方标准矢量插槽，待品牌部标准文件到位后一键替换全库生效。
3. **纯内网数据安全**：所有 HTML 静态扫描拦截外链 URL；渲染进程完全运行在员工本机；会话临时目录支持一键清理，业务文档内容全程不出集团内网。

---

## 七、 分阶段开发计划与验收标准（DoD）

### Phase 1：纯前端高定版（共享底座 + 视觉内核 A）

| 任务编号 | 开发模块 | 核心交付物 | 验收标准（Definition of Done） |
| :--- | :--- | :--- | :--- |
| **P1-1** | 模板参数化改造 | `scripts/render_template.py` + 8 套纯前端模板 JSON Schema | 8 大场景均支持动态条目增减、有/无二维码自动切换版式、一键切换 4 套比亚迪配色 |
| **P1-2** | 状态持久化与微调 | `scripts/patch_poster.py` + `poster_state.json` 协议 | 改字/改色/增删二维码不破坏原版式，端到端重出耗时 `< 3s` |
| **P1-3** | 离线渲染与增强硬检 | `scripts/render_and_inspect.py`（含寡字检测 + 断网拦截） | 断网环境下 16 套模板渲染 `100% PASS`，能自动拦截外网 CDN 并检出末行单字寡行 |
| **P1-4** | `Qwen-VL` 质检适配 | `scripts/vlm_critic.py`（OpenAI 兼容接口配置化） | 支持内网 `BASE_URL/API_KEY` 配置，返回标准 JSON，严格限制 `Max Retry = 2` |
| **P1-5** | Skill 核心指令与联调 | `SKILL.md` + `references/` 规范文档 + 端到端实测 | 完整跑通：长文档输入 → 1轮选版 → 模板出图 / 自由写码出图 → 多轮微调闭环 |

### Phase 2：防御型生图视觉包挂载（视觉内核 B）

| 任务编号 | 开发模块 | 核心交付物 | 验收标准（Definition of Done） |
| :--- | :--- | :--- | :--- |
| **P2-1** | 预烘焙生图模板上线 | 启用 `manifest.json` 中 8 套 `tpl_b_*` 模板与 `picker.png` | 底座零代码改动，聊天框选版平滑呈现“纯前端 + 生图大片”双选项 |
| **P2-2** | `Qwen-Image 2.1` 适配 | `scripts/image_gen_adapter.py` + `hybrid-ai-visual-spec.md` | 自由分支支持 `visual_mode="ai_illustration"`，输出受控无字抽象主视觉 |
| **P2-3** | 视觉熔断自动降级 | `vlm_critic.py` 底图质量判定 + 内核 A 自动回退逻辑 | 模拟生图超时/崩坏图时，自动无感回退纯前端高定背景，出图成功率 100% |
