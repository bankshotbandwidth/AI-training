# Phase 2 防御型生图视觉包规范（Hybrid AI-Visual Kernel B）

本规范用于将**离线精选底图池（`assets/curated_heroes/`）**与**宿主内置实时生图工具（`{{TOOL_IMAGE_GENERATE}}`）**安全挂载到海报制作 Skill 中，兼顾顶级视觉上限与 100% 线上交付稳定性。

---

## 一、 视觉路由优先级（由稳到活）
1. **`curated_hero`（首选推荐，0 等待、100% 良率）**：读取 `assets/curated_heroes/manifest.json`，按 `scenario` + `tone`（`light`/`dark`）直接命中预置设计师级无字底图。
2. **`ai_illustration`（可选实时增强开关）**：仅当预置库无匹配题材且用户明确需要定制画面时，调用宿主内置 **`{{TOOL_IMAGE_GENERATE}}`** 实时生成 16:9 横版无字底图。
3. **`pure_frontend`（保底熔断内核）**：上述任一环节缺失文件、工具超时报错、或经 `{{TOOL_VLM_INSPECT}}` 判定生图畸变不可用时，**自动无感降级回 Phase 1 纯前端平面构成内核**。

---

## 二、 双防御式视窗构图规范（严禁全屏裸铺生图）
1. **`top_feather`（竖版顶部羽化视窗）**：AI 底图仅占顶部 `35%~42%`，经多段 CSS `linear-gradient` 无缝羽化融入画布背景色，下半屏文字区 100% 纯净可读。
2. **`side_feather`（`16:9` / `2.35:1` 横版右侧羽化视窗）**：AI 底图仅占右侧 `52%`，左侧经水平渐变无缝融进背景色，左侧标题与信息区零干扰。
3. **`framed_cutout`（几何圆角画框视窗）**：当底图本身画面很满、无留白时，将其锁入独立圆角微光画框内展示，上下文字绝对清晰。

---

## 三、 实时生图安全 Prompt 护栏与熔断规则
- **题材转译**：必须将中文业务需求转译为高良率抽象题材（3D 玻璃/金属几何、建筑光影、流光丝绸、微距材质），**严禁生成写实人物、手部、具体车型或文字**；
- **强制后缀**：`16:9 landscape, minimalist studio lighting, clean negative space at bottom, STRICTLY NO text, NO letters, NO numbers, NO logos, NO human faces.`
- **多轮微调锁底图**：进入 `PATCH_TEXT` / `PATCH_STYLE` / `PATCH_QR` 微调时，强制锁定 `hero_locked: true`，**绝不重新调用 `{{TOOL_IMAGE_GENERATE}}`**。
