# 一文看懂：企业级「海报制作 Skill」工作原理与使用指南

> **写给谁看**：产品经理、研发工程师、测试同学、以及准备在桌面智能体中接入或二次扩展本 Skill 的所有同事。  
> **阅读时间**：约 5 分钟（零前置门槛，大白话讲透每一个模块）。  
> **交互式网页版**：下载仓库后可直接用浏览器双击打开 [SKILL_GUIDE.html](SKILL_GUIDE.html)（纯离线，无需联网）。

---

## 一、 一句话看懂：这个 Skill 到底是干嘛的？

集团同事在办公时经常要做**招聘海报、会议议程、培训宣传、正式邀请函、产品上线、安全合规、活动招募、大屏欢迎页、公众号头图**。  
以前找设计排队要 2~3 天，自己用 PPT 拼又不好看；直接让 AI 文生图画整张海报，又会出现**中文乱码、小字糊成一团、二维码扫不出来、改两个字整张图重画变样**的致命问题。

**本 Skill 的核心解法（用“前端代码排版”代替“AI 硬画文字”）：**
1. **文字与结构**全部用 **HTML + CSS** 精准排版（字体 100% 锐利、对齐像素级精确、改两个字 1 秒重出）；
2. **背景主视觉**采用 **「纯前端平面构成 + 40 张离线精选无字底图」** 双视觉内核（零生图等待、100% 不画崩）；
3. **出图与质检**全部在员工本机浏览器离线完成，**DOM 硬检 + 多模态看图双把关**，确保发给同事的每一张图都能直接发群或对外使用。

| 对比维度 | 纯 AI 文生图画整张海报 | 本 Skill（HTML 排版 + 双视觉内核） |
| :--- | :--- | :--- |
| **中文文字清晰度** | 经常乱码、缺笔画、小字模糊 | **100% 矢量级锐利，绝不乱码** |
| **二维码与品牌规范** | 经常画成假二维码扫不出、Logo 变形 | **离线生成真实可扫矢量二维码，中台去部门化** |
| **“把 14:00 改成 14:30”** | 重画整张图，原本满意的版式全变样 | **锁死版式与底图，1.5 秒局部改字重出** |
| **纯内网运行能力** | 强依赖外网/高配生图 GPU 排队 | **100% 离线可用，零外网 CDN，单张出图仅 0.4s** |

---

## 二、 全工作流程全景图（看懂一张海报是怎么诞生的）

```mermaid
flowchart TD
    A["1. 同事发需求\n(一句话 / 千字文档 / 参考图 / 修改指令)"] --> B{"当前会话是否\n已有 poster_state.json?"}

    B -->|"是：老图微调\n(改字/换色/开关二维码/回滚)"| P["第五步：增量 Patch 引擎\n(patch_poster.py)\n锁死原版式与底图，只改目标字段"]

    B -->|"否：首次制作"| C["第一步：理解意图 + 提炼短文案\n1. 识别8大场景 or 长尾自定义\n2. 千字公文浓缩成海报短句\n3. 判断是否需要二维码(默认关闭)"]

    C --> D["聊天框发送：文案草稿 + 场景 picker.png 选版图\n(缺时间/地点时在此轮一次性追问)"]

    D --> E{"同事怎么选？"}

    E -->|"选 1/2 号模板"| F1["分支 A：参数化模板引擎\n(render_template.py)\n支持动态条目与长图自动扩容"]
    E -->|"非标画幅(16:9大屏/公众号头图)\n或复杂混搭(柱状图/对比表/嘉宾墙)"| F2["分支 B1：10大乐高积木引擎\n(compose_blocks.py)\n按积木 JSON 秒级自由拼装"]
    E -->|"完全自由定制风格"| F3["分支 B2：受控自由写码\n(遵循 pure-frontend-craft.md)\n先定 Design Spec 再写内嵌 HTML"]

    subgraph VISUAL ["可插拔双视觉内核"]
        V1["内核 A (默认)：纯前端高定\n得意黑/思源字体 + SVG噪点 + 弥散光 + 几何SVG"]
        V2["内核 B (增强)：40张离线精选底图池\n顶部羽化 / 横屏侧边羽化 / 几何画框\n(可选实时生图，失败自动降级内核A)"]
    end

    F1 --> VISUAL
    F2 --> VISUAL
    F3 --> VISUAL

    VISUAL --> G["生成 100% 自包含 poster.html\n(CSS全内嵌 + 离线字体 + 可选矢量二维码)"]
    P --> G

    G --> H["第三步：本机离线渲染 + 5维硬检\n(render_and_inspect.py)\n调用本机 Edge/Chrome 导出 @2x 高清图\n查：破图 / 溢出 / 碰撞 / 外链 / 中文单字寡行"]

    H -->|"发现硬伤：自动扩长图或修DOM"| G
    H -->|"5维硬检全绿 (0报错)"| I["第四步：多模态视觉终检\n调用 multimodal_understanding\n查对比度、美观度、漏填占位符 (最多重试2次)"]

    I -->|"有视觉瑕疵且重试<2"| G
    I -->|"终检通过"| J["聊天框交付高清 PNG 成品图！"]
```

### 多轮微调时序图（为什么改两个字只要 1.5 秒且绝不变样？）

```mermaid
sequenceDiagram
    actor Colleague as 集团同事
    participant Agent as 桌面智能体
    participant Engine as 本地引擎 (patch_poster + render)

    Colleague->>Agent: "帮我做一张周五培训海报，不要二维码"
    Agent->>Colleague: 发提炼好的文案草稿 + 培训场景 picker.png 选版图
    Colleague->>Agent: "选 1 号模板，时间是 14:00-17:00"
    Agent->>Engine: 生成 poster_state.json + poster.html + poster_v1.png
    Engine-->>Agent: 5维硬检 PASS + 多模态看图 PASS
    Agent->>Colleague: 发送高清海报 poster_v1.png
    Colleague->>Agent: "把 14:00 改成 14:30，主色调换成红色"
    Agent->>Engine: 走 patch-text + patch-style (锁死底图与结构，不重排)
    Engine-->>Agent: 1.5秒输出 poster_v2.png
    Agent->>Colleague: 秒级返回更新后的高清海报
    Colleague->>Agent: "还是第一版好看，退回第一版"
    Agent->>Engine: 执行 rollback --rev 1
    Agent->>Colleague: 立即恢复第一版海报
```

---

## 三、 大白话拆解：仓库里每个部分到底是干嘛的？

把整个 Skill 想象成一家**全自动平面设计工作室**，每个目录都有清晰的分工：

### 1. 大脑与指挥手册（告诉智能体怎么干活）
| 文件 | 角色比喻 | 具体作用 |
| :--- | :--- | :--- |
| **`SKILL.md`** | **项目总监 SOP** | 智能体读的第一份文件。规定了完整 5 步工作流、中台去部门化硬规则（严禁写死“大数据管理部”或强塞二维码）、以及内部视觉工具 `multimodal_understanding` 和 `text2img-drawer` 的调用规范。 |
| **`references/copywriting-rules.md`** | **资深文案编辑** | 教模型把 1500 字会议纪要/招聘 JD 浓缩成海报短句（标题≤11字、描述≤42字），并规定了 8 大场景缺什么信息才追问。 |
| **`references/pure-frontend-craft.md`** | **4A 平面艺术总监** | 融合业界顶尖前端设计 Skill 精髓：强制先定流派再写码、Anti-Slop 反廉价紫蓝渐变黑名单、纯代码五大质感武器（纸张噪点、出血水印、弥散光、瑞士网格、几何 SVG）。 |
| **`references/lego-blocks-spec.md`** | **版式积木手册** | 规定 5 大办公画幅（`9:16` / `3:4` / `16:9` / `1:1` / `2.35:1`）、10 大乐高积木用法，以及“用户发参考图 → 反推配色风格”的迁移流程。 |
| **`references/hybrid-ai-visual-spec.md`** | **生图安全守门员** | 规定离线 40 张精选底图如何按明暗调匹配，以及实时生图失败/出崩图时如何自动熔断降级回纯前端内核。 |

### 2. 核心生产车间（`scripts/` 里的 6 个零外网依赖 Python 脚本）
| 脚本 | 一句话作用 | 关键亮点 |
| :--- | :--- | :--- |
| **`render_template.py`** | **标准模板流水线** | 读取 `poster_state.json`，输出 100% CSS 内嵌的自包含 HTML。支持 8 大场景、标题字号随中英字数自动防寡字缩放、条目多时自动切长图、无二维码自动切无码底栏。 |
| **`compose_blocks.py`** | **乐高积木与多画幅车间** | 应对千奇百怪的需求！支持把 `masthead`、`hero`、`kpi_wall`、`guest_wall`（嘉宾墙）、`timeline`、`comparison`（双栏对比）、`process_steps`（流程条）、`quote_callout`（金句）、`svg_bar_chart`（原生柱状图）、`footer` 任意拼装，并挂载 3 种防御式 AI 视窗（`top_feather` / `side_feather` / `framed_cutout`）。 |
| **`patch_poster.py`** | **秒级改字与时光机** | 维护 `poster_state.json` 与历史快照，支持 `patch-text`（改字）、`patch-style`（换色）、`patch-qr`（开关二维码）、`rollback`（一键回滚历史版本）。 |
| **`render_and_inspect.py`** | **离屏印刷机 + 5 维质检员** | 自动找员工电脑自带的 Edge 或 Chrome（不用下载 200MB 浏览器！），强制断网拦截一切外链，导出 `@2x` 超清图；同时检测破图、溢出（支持 `--auto-long` 自动拉长）、越界、文字碰撞和**中文末行单字寡行**。 |
| **`make_qrcode.py`** | **离线二维码雕刻机** | 零三方库纯 Python 实现，把报名/投递链接秒转高清矢量 SVG 二维码（真实可扫），内网免装任何 pip 包。 |
| **`font_loader.py`** | **离线字体管家** | 自动扫描 `assets/fonts/` 里的免费商用字体并生成本地 `@font-face`，彻底摆脱“系统微软雅黑 PPT 味”。 |

### 3. 顶级离线素材库（`assets/` + `template_library/`）
* **`assets/fonts/`（4 款 SIL OFL 1.1 免费商用离线字体）**：
  * `SmileySans-Oblique.woff2`（得意黑 · 速度感展示大标题）
  * `NotoSansSC-Variable.ttf`（思源黑体全字重 · 锐利正文）
  * `NotoSerifSC-Variable.ttf`（思源宋体全字重 · 邀请函与东方美学）
  * `BarlowCondensed-Bold.ttf`（DIN 风格 · 巨型 KPI 数字与时间轴）
* **`assets/curated_heroes/`（40 张离线精选无字底图，总计仅 14.5 MB）**：
  8 大场景 × 每场景 5 种风格（涵盖明/暗、科技/极简/东方/高活力），线上 0 等待、100% 不画崩：

![40张离线精选底图库全景墙](../assets/curated_heroes/00_curated_heroes_40_wall.png)

* **`template_library/`**：8 大场景 × 2 套（共 16 套）自包含示范模板、高清 `preview.png` 及供聊天框发送的选版拼图 `picker.png`。

### 4. 质量保障实验室（`tests/`）
* 包含分节点单元测试（`test_step1` ~ `test_step3`）、Phase 1.5 多画幅与乐高测试、Phase 2 40 图视觉包测试、全链路端到端套件 `run_e2e_suite.py`，以及 **`eval_dataset.jsonl`（50 条真实办公黄金评测集）**。

---

## 四、 3 个真实办公场景，看它怎么干活

### 场景 1：HR 扔进 1000 字招聘 JD（走「标准模板分支」）
1. **同事**：贴入 1000 字 4 岗位招聘文档，说“帮我做张社招海报”。
2. **Skill 动作**：识别为 `01_external_recruitment`，浓缩 4 个岗位精炼短文案，发出草稿 + 招聘选版图 `picker.png`。
3. **同事**：“选 1 号，不需要二维码”。
4. **出图**：`render_template.py` 发现有 4 个岗位自动开启 `auto-long` 长图，关闭二维码槽位，0.4 秒渲染 `@2x` 超清图，过 DOM 硬检 + 多模态看图后交付。

### 场景 2：业务部门做「季度复盘长图」或「16:9 会议室大屏」（走「乐高积木分支」）
1. **同事**：“我是腾势数字化运营部，帮我做一张 Q4 复盘长图，要有 3 个大 KPI 数字、各场景提效柱状图、新旧模式对比表、3 位导师墙和明年三步计划”。
2. **Skill 动作**：不硬套死板模板，直接调用 `compose_blocks.py` 拼装 `masthead(DENZA)` + `hero` + `kpi_wall` + `svg_bar_chart` + `comparison` + `guest_wall` + `process_steps` + `footer` 8 块积木，挂上得意黑与 Barlow 字体，10 秒交付。

### 场景 3：同事对刚出的海报说“把时间改一下，换个红色”（走「增量 Patch 分支」）
1. **Skill 动作**：检测到当前会话已有 `poster_state.json`，直接调用 `patch_poster.py patch-text` 和 `patch-style`，**锁死原版式与底图**，1.5 秒输出新图；如果同事反悔，一句“退回上一版”即可 `rollback` 无损恢复。

---

## 五、 研发接入与后续运营 FAQ

1. **接入到桌面智能体需要改什么？**
   根目录 `SKILL.md` 已直接绑定 **`multimodal_understanding`**（多模态视觉质检）与 **`text2img-drawer`**（文生图可选增强），开箱即用；只需确认本机 Python 环境与聊天框图片路径格式即可上线。
2. **以后每逢春节、端午、司庆，怎么给它加新底图？**
   完全不用改代码！把新做好的无字横版底图放进 `assets/curated_heroes/<场景>/` 目录，在 `assets/curated_heroes/manifest.json` 里加一行记录（写明 `scenario`、`tone`、`style_tag`）即可立刻生效。
3. **员工电脑完全断网能用吗？**
   **100% 可以！** 字体、40 张底图、二维码算法、CSS 样式全部离线内置；渲染直接复用 Windows 自带的 Edge 或 Chrome，并自动拦截所有外网请求，彻底杜绝内网白屏。
