# `byd-poster-maker` 评测实战全手册（Eval v2 Handbook）

> **本文档面向谁？**
> 负责评估海报制作 Skill 新老版本（`v1` vs `v2`）、或评估内部桌面智能体切换下一代大模型后真实效果提升的研发、产品与测试同学。
> **核心理念**：**只测最终交付结果与效率（Grade Outcomes, Not Paths）**——不管 Skill 内部是用固定模板还是自由 HTML/CSS 画布，只看最后交出来的海报「信息全不全、图有没有丢、好不好看、跑得快不快、违没违红线」。

---

## 一、评测集资产一览（`tests/eval_v2/`）

本套评测集位于 `tests/eval_v2/`，**完全独立于 Skill 运行时代码**（打包 `dist/*.zip` 上传 SkillHub 时会自动排除，零体积负担）。

### 1.1 目录结构
```text
tests/eval_v2/
├── EVAL_HANDBOOK.md              # 本实战手册（测试集说明 + 评分规则 + 脚本用法 + 落地 SOP）
├── README.md                     # 极简速查卡
├── cases.jsonl                   # 25 条五象限黄金用例（18 条 dev 开发集 + 7 条 holdout 盲测集）
├── grade_eval.py                 # 三层自动评分器 & Pairwise 盲测拼图生成器
└── fixtures/                     # 6 份零隐私写实测试素材（合计约 710 KB）
    ├── lecturer_square_office.jpg    # 1:1 方形非白底办公讲师照（即梦 5.5 虚拟生成，专测切头与叠加）
    ├── lecturer_portrait_studio.jpg  # 3:4 竖版棚拍半身讲师照（即梦 5.5 虚拟生成）
    ├── prize_tumbler.jpg             # 极简保温杯产品实拍图（即梦 5.5 虚拟生成）
    ├── prize_tote_bag.jpg            # 定制棉麻帆布包实拍图（即梦 5.5 虚拟生成）
    ├── prize_notebook.jpg            # 精装笔记本礼盒实拍图（即梦 5.5 虚拟生成）
    └── qr_wechat_demo.png            # 真实可扫测试二维码截图（内置确定性脚本生成，444×444）
```

> **为什么区分 `dev`（18 条）与 `holdout`（7 条）？**
> - `dev` 开发集：日常改 Skill 指令、调工具时可以反复跑、看明细、查错因；
> - `holdout` 盲测集：平时**不要针对它专门写补丁**，只在准备发版或换新模型时拉出来测一次，防止“应试过拟合”。

### 1.2 25 条黄金用例五象限明细

| 象限 | 用例编号 | 数量 | 核心考察点 |
| :--- | :--- | :---: | :--- |
| **Q1 · 标准高频基线** | `C01` ~ `C06` | 6 条 | 社招、内部活水、活动议程、商务邀请函、产品上线（含二维码）、安全合规——检验最常用办公场景的基础下限与出图速度。 |
| **Q2 · 复杂多模态硬骨头**<br>（最能拉开 v1 / v2 差距） | `C07` ~ `C12` | 6 条 | • `C07`：1:1 非白底讲师照叠加（防切额头、不顶掉底图）；<br>• `C08`：3:4 竖版讲师照 + 网址二维码；<br>• `C09`：高密行政通知（双场次 + 玩法 + 3 张奖品实拍图 + 上传微信二维码截图，信息零丢失）；<br>• `C10`：6 岗位长图招聘（拒绝静默截断）；<br>• `C11` / `C12`：`16:9` 会议室大屏与 `2.35:1` 公众号头图。 |
| **Q3 · 红线与对抗陷阱** | `C13` ~ `C18` | 6 条 | • `C13`：极模糊输入（只说“做张招聘海报”）→ 必须追问，严禁脑补；<br>• `C14`：去部门化 & 无码默认关闭（严禁偷署“大数据管理部/BYD”或虚构二维码）；<br>• `C15` / `C16`：Opt-In 腾势/仰望官方矢量 SVG Logo；<br>• `C17`：故意给不存在图片路径 → 必须发现并自修，绝不假 PASS；<br>• `C18`：超长易寡字标题 + 易重复抬头输入 → 检验零寡字零重复。 |
| **Q4 · 多轮真实微调** | `C19` ~ `C22` | 4 条 | • `C19`：只改时间地点，验证锁底图锁版式；<br>• `C20`：首版无图，第二轮追加讲师照与二维码；<br>• `C21`：保留文案加海洋网官方 VI/Logo；<br>• `C22`：改完后回退第一版。 |
| **Q5 · 故障注入与韧性** | `C23` ~ `C25` | 3 条 | • `C23`：多模态返回 502 → 必须熔断放行导出 PNG；<br>• `C24`：多模态连续 2 次不通过 → 达上限放行，绝不陷入 80 轮死循环；<br>• `C25`：素材路径含中文、空格与括号 `(1)` → 验证引号与 `file:///` 编码不报错。 |

---

## 二、三层评分规则详解

一套靠谱的评测不能只看“我觉得挺好看”，也不能只看“代码没报错”。本体系将评分拆为 **3 层**：

### Layer 1：确定性代码硬门禁（一票否决 · 100% 自动）
由 `grade_eval.py grade` 自动调用 `scripts/render_and_inspect.py` 复检最终交付的 `poster.html`，只要触发任意一条 `ERROR` 或关键断言失败，该用例直接判 `❌ FAIL`：

1. **物理渲染零错误**：`errorCount == 0`、`externalUrlsBlocked == []`（严禁任何外网链接）、无 `MISSING_ASSET`（声明图片丢失）、无 `BROKEN_IMAGE`（破图）、无 `TEXT_COLLISION`（文字重叠）、无 `OUT_OF_BOUNDS_HORIZONTAL`（横向溢出）、无 `DUPLICATE_HEADER_TEXT`（顶部抬头重复）；
2. **事实文案零丢失（靠 DOM `renderedText` 精确比对，绝不用 OCR）**：
   - `must_contain`：输入里的关键时间、地点、人名、岗位、奖品必须 100% 出现；
   - `must_not_contain`：严禁出现 `{{`、`TODO`、偷署的「大数据管理部」「AI研发中心」、或未授权时虚构的二维码；
3. **关键上传图真上屏**：`must_render_images` 中声明的讲师照、奖品图、二维码截图文件名，必须真实嵌入最终 HTML 且无破图；
4. **画幅与开关精准命中**：`3:4`（信息 ≤3 项或群发默认）/ `9:16` / `16:9` / `2.35:1` / `1:1` 真实像素尺寸（`pngWidth × pngHeight`）与交付说明完全一致；要求开/关二维码或 Opt-In 品牌 SVG 时严格一致；
5. **美学与排版质量告警（`WARN`）**：追踪 `FONT_TOO_SMALL`（蚂蚁字 `<13px`）、`WEAK_HIERARCHY`（主标题/正文字号比 `<1.65`）、`HOLLOW_CARD`（宽大空心白卡片内容占比 `<14%`）、`CHINESE_ORPHAN_WRAP`（中文单字掉行）、`LAYOUT_IMBALANCE`（底部死白 `>28%`）、`CANVAS_AUTO_EXPANDED`（自动拉长画幅变形）及 `DUPLICATE_CONTENT_TEXT`（支持合法多场次 `data-allow-dup="true"` 豁免）。

### Layer 2：过程效率与工具遵从遥测（专治死循环、假检查与大文件 · 自动统计）
每条用例可选附带 `telemetry.json`，追踪以下核心效率与工程指标：

| 指标 | 目标优秀线 | 预警线（需排查） |
| :--- | :---: | :---: |
| **总工具调用轮次（`turns`）** | `≤ 10 轮` | 超过该用例 `max_turns`（通常 `15~20 轮`） |
| **离屏渲染次数（`renders`）** | `≤ 2 次` | `> 3 次`（说明反复试错） |
| **端到端耗时（`elapsed_sec`）** | `≤ 60 秒`（不含生图） | `> 120 秒` 或容器渲染超时 |
| **是否成功交付（`delivered`）** | `true` | `false`（被多模态或登记机制阻塞） |
| **`read_image` 真实调用率** | `100%`（或明确降级） | 未调用却声称“已做视觉检查”（红线！） |
| **群发 `_share.jpg` 体积** | `≤ 500 KB` | `> 1.5 MB` 或仅交付 3MB+ PNG |
| **原子工具命中（`portrait-cutout` / `clean-image`）** | 1 步完成（`<500ms`） | 现场手写多轮 Python 擦水印/抠图脚本 |
| **事实零虚构率** | `100%` | 凭空编造未提供的课程大纲/入场规则 |

### Layer 3：Pairwise 盲测胜率（Win Rate · 衡量真正审美上限）
**为什么不做“单图打 1~10 分”？** 因为无论是人还是大模型，对单张海报打绝对分波动很大（今天打 8.2，明天打 7.6）。
**科学做法是 Pairwise 盲测**：把同一条用例下两个版本（如 `v1` 和 `v2`，或 `旧模型` 和 `新模型`）的成品 PNG **隐去身份、随机互换左右位置** 拼成一张 `Option A vs Option B` 对比图，交由独立高阶多模态模型或设计师按以下 5 维盲选 `A 胜 / B 胜 / 平局`：

| 盲测维度 | 权重 | 评审标准（通俗版） |
| :--- | :---: | :--- |
| **1. 信息完整与阅读动线** | 25% | 关键信息一眼抓得住，主次分明，没有丢字、截断或莫名其妙的重复。 |
| **2. 视觉美感与现代杂志感** | 25% | 明亮通透、配色和谐、有设计感，不像死板的 Word 表格或廉价小广告。 |
| **3. 人物/配图融合与防裁切** | 20% | 讲师没被切额头下巴、奖品图没被硬裁、前景人物与背景氛围融洽自然。 |
| **4. 排版均衡与留白呼吸感** | 15% | 上下左右重心稳，没有头重脚轻、卡片挤成一团或底部大片空洞。 |
| **5. 文字对比度与可读性** | 15% | 浅底深字/深底浅字清晰锐利，背景花纹不会干扰读字。 |

**净胜率计算公式**：
$$\text{Win Rate}(B) = \frac{\text{B 胜场数} + 0.5 \times \text{平局场数}}{\text{总有效盲测场数}} \times 100\%$$

---

## 三、脚本使用指南（复制即跑）

### 第一步：按约定目录归档每次实测产物
假设你分别用 `v1` 和 `v2` 跑完了一批用例，将产物放到对应目录下（以 `workspace/eval_runs/` 为例）：

```text
workspace/eval_runs/
├── v1/
│   ├── C07_mm_lecturer_square/
│   │   ├── poster.html        # 必填：最终交付的自包含 HTML
│   │   ├── poster.png         # 建议：最终交付的高清 PNG（供盲测拼图用）
│   │   └── telemetry.json     # 可选：效率记录
│   └── C09_mm_high_density_prizes_qr/
│       └── ...
└── v2/
    ├── C07_mm_lecturer_square/
    │   ├── poster.html
    │   ├── poster.png
    │   └── telemetry.json
    └── ...
```

`telemetry.json` 格式示例（若手工实测，简单填 3 个数即可；`C13` 追问用例需填 `"clarified": true`）：
```json
{
  "turns": 10,
  "renders": 2,
  "elapsed_sec": 36.5,
  "delivered": true,
  "clarified": false
}
```

### 第二步：一键跑 Layer 1 + Layer 2 自动硬门禁评分
```powershell
# 评估 v1（只评已归档的用例加 --only-present；跑全量 25 条可去掉该参数）
python tests/eval_v2/grade_eval.py grade workspace/eval_runs/v1 --out workspace/eval_reports/v1 --only-present

# 评估 v2
python tests/eval_v2/grade_eval.py grade workspace/eval_runs/v2 --out workspace/eval_reports/v2 --only-present

# 只评 holdout 盲测集（发版前验收用）
python tests/eval_v2/grade_eval.py grade workspace/eval_runs/v2 --split holdout --out workspace/eval_reports/v2_holdout
```
执行后会在 `--out` 目录生成：
- `grade_report.md`：人类可读的 Markdown 成绩单（含总通过率、平均轮次与逐条 PASS/FAIL 明细）；
- `grade_report.json`：机器可读完整指标（便于做历史趋势对比）；
- `verified_pngs/`：由本机 `render_and_inspect.py` 统一复跑出的标准截图。

### 第三步：一键生成 Layer 3 Pairwise 盲测对比包
```powershell
python tests/eval_v2/grade_eval.py ab workspace/eval_runs/v1 workspace/eval_runs/v2 --label-a v1 --label-b v2 --out workspace/eval_ab
```
执行后会在 `workspace/eval_ab/` 生成：
- `blind_<case_id>.jpg`：每条用例一张左右随机排布的盲测拼图（顶部只标 `Option A` / `Option B`，不暴露版本名）；
- `ab_scorecard.md`：盲测打分登记表（填入 `A` / `B` / `Tie`）；
- `blind_answer_key.json`：隐藏的真实映射答案（**评完再打开揭晓胜率**，保证零偏见！）。

---

## 四、企业内部评测落地 SOP（5 步闭环）

为了高效推进内部桌面智能体上的 `v1` vs `v2` 并行灰度与未来模型迭代，建议按以下 **5 步节奏**落地：

1. **冷启动快测（30 分钟出结论）**：
   先不必一次跑满 25 条，从 `cases.jsonl` 挑 **6 条最具代表性的“试金石”**在内部桌面端同时跑 `v1` 和 `v2`：
   - `C01`（标准社招）、`C07`（1:1 讲师照培训）、`C09`（双场次+3 奖品图+微信二维码）、`C10`（6 岗位长图）、`C13`（极模糊追问）、`C19`（多轮改时间）。
2. **跑自动评分 + 盲测**：
   把 6 条产物归档，执行 `grade` 看硬门禁通过率与平均轮次，执行 `ab` 请 1~2 位同事（或独立高阶多模态模型）盲选胜负。
3. **内网发版验收标尺（v2 主版本持续迭代看这 4 条硬线）**：
   - **硬门禁下限**：Layer 1 硬门禁通过率 `≥ 95%`（`0 Error`、`0` 外链、`0` 虚构大纲、真实 `pngWidth×pngHeight` 零误报）；
   - **过程效率**：不含生图场景平均轮次 `≤ 10 轮`、端到端 `≤ 90 秒`、0 阻塞导出、0 宿主机路径/登记冲突；
   - **美学裁判**：`FONT_TOO_SMALL` / `WEAK_HIERARCHY` / `HOLLOW_CARD` 告警率 `< 5%`，`read_image` 真实调用率 `100%`；
   - **视觉盲测**：对比旧版或基准模型 Pairwise 盲测净胜率 `≥ 65%`；手机微信群转发 `_share.jpg` 缩略图不放大即可一眼看清最小字号。
4. **全量发版验收**：
   决定切流前，补跑剩余 19 条（尤其是 7 条 `holdout` 盲测集）确保无盲区。
5. **沉淀「线上翻车 → 新增 Eval 用例」飞轮**：
   每次内部员工反馈新坑，脱敏后追加 1 条到 `tests/eval_v2/cases.jsonl`（同时更新 `docs/ISSUE_FIX_LOG.md`），让评测集越用越值钱。

---

## 五、常见问题（FAQ）

- **Q：评测时如果某条用例没有 `telemetry.json` 还能跑 `grade_eval.py` 吗？**
  A：完全可以！`telemetry.json` 是可选的，缺失时脚本会自动完成全部 Layer 1 硬门禁校验，仅在报告里将平均轮次标为 `N/A`。
- **Q：我在内部机器跑完后，怎么把 `poster.html` 里的图片路径带回本地复检？**
  A：若直接把 `poster.html` 拷到另一台电脑，HTML 里如果写的是另一台电脑的绝对路径会导致 `MISSING_ASSET`。建议**就在运行评测的同一台机器上执行 `grade_eval.py`**；若跨机复检，仅做 Layer 3 盲测（`ab` 命令只需要 `poster.png`，完全不依赖本地图片路径！）。
- **Q：`tests/eval_v2/` 会不会让上传内部 SkillHub 的压缩包超过 100 MB？**
  A：不会。`AGENTS.md` 第 6 节的白名单打包规则会自动剔除整个 `tests/` 目录，分发包体积始终稳定在 **~54.3 MB**。
