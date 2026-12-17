# 项目交接文档（Handoff Guide）— `byd-poster-maker` 企业级海报制作 Skill

## V4 接手点 · 2026-12-17

开发分支为 `V4`（大写），起点为 `exp/v3-procedural@f940741`。保留 v3 运行时与分发包，当前只交付测试环境与改造依据。先在浏览器打开 [架构与视觉诊断](V3_ARCHITECTURE_VISUAL_REVIEW.html)，再看 [实施方案](V4_IMPLEMENTATION_PLAN.md) 第 04、07、08 节。方案中的时间目标和开发任务尚待逐项验收。

### 新机器首次运行

使用 Python 3.10+，建议新机器使用独立的克隆目录。在仓库根目录运行以下命令。第一条在 .venv 安装依赖、探测本地浏览器并运行离线测试，缺少可用浏览器时尝试安装 Chromium。安装需要访问软件包源，离线验证本身不调用模型。

```powershell
python tests/setup_v4.py
.\.venv\Scripts\python.exe tests/run_deepseek_1017.py --list
.\.venv\Scripts\python.exe tests/run_deepseek_1017.py --case C03 --auto-confirm
```

Linux 或 macOS 将第二、三行的解释器改为 `.venv/bin/python`。受限环境可提前安装浏览器并设置 PLAYWRIGHT_CHROMIUM_PATH。第三条会产生云端调用费用，只能使用允许外发的测试材料。首次交互粘贴北京百炼工作空间的兼容接口根地址和密钥，均隐藏输入。仅地址保留在本机忽略目录。无人值守时由本机配置 POSTER_ALIYUN_BASE_URL 和 POSTER_ALIYUN_API_KEY。详见 [1017 测试说明](DEEPSEEK_1017_TESTING.md)。

### 已验证的范围

- T00 已完成测试入口。通道 A 加载当前 SKILL.md，模型调用离线工具、真实渲染与读图，保留每轮耗时及工具状态。25 条用例可选，尚未全量实跑。完整 DeerFlow、企业生图、Linux 宿主、真实上传登记与分位数仍需单独测量。
- 阿里云 C03 单次样本为 12 轮 1017、15 次工具调用、2 次渲染，首张合格图 18.681 秒，完成本地登记 31.147 秒。独立复渲染通过，模型仍补写了未经提供的议程说明。保留此现象供 T01 对照。模型输出具有随机性，不把这次耗时当作性能保证。
- 原始会话与输出留在原机器。新机器通过上述命令重新生成。比对时确认 telemetry.json 中 endpoint 为 aliyun、returned_model 为 deepseek-v4.1-flash-1017、source 为 api。

### 下一项工作 · T00 + D01

1. 先复现通道 B 的内容缺失。复制 `references/brief-example.json` 到隔离目录，补齐四条时间与标题，执行 `python scripts/multi_variant.py --help` 核对参数，再用 `--hero-rows 2` 生成六个候选，留存候选和 variants_report.json。
2. 按 [实施方案](V4_IMPLEMENTATION_PLAN.md) 的第一张开发任务单建立 D01 正例和交换时间的负例。对每张可选稿检查四组时间与标题是否在同一可见分组。记录当前 all_pass、首个候选、首次合格、最终交付、错误码及耗时。C03 单稿通过不能替代这组验证。
3. 基线可复现后，再动 `scripts/layout_archetypes.py` 与 `scripts/multi_variant.py`。本批只处理内容与候选选择，避免同时改视觉范本、字体和素材库。用相同输入复测，按 AGENTS.md 执行相关回归与发布检查。

## 历史交接记录

以下时间和分支描述保留作为历史参考。当前分支进度以上方 V4 接手点为准。

> **文档目的**：供新开会话的 AI Agent 或研发同学在 2 分钟内完整接手本项目，无需回翻历史长对话即可直接开展后续迭代、端到端验收或内网生产部署。
> **最后更新**：2026-12-09 | **当前 Git 基线**：`main` @ `ea5c8f6`（已同步至远端）

---

## 1. 项目定位与双环境部署说明

| 项目 | 说明 |
|---|---|
| **项目名称** | `byd-poster-maker`（企业级纯内网离线海报制作 Skill） |
| **业务归属** | 比亚迪（BYD）中台通用能力，面向全集团各事业部及子品牌（王朝、海洋、腾势、方程豹、仰望、弗迪、研究院、职能部门等） |
| **本地工作区** | `d:\04_个人\海报制作skill` |
| **GitHub 仓库（内网发行版）** | `https://github.com/bankshotbandwidth/AI-training`（分支 `main`） |
| **内网发行版视觉工具绑定** | 已直接绑定内部视觉质检工具 **`multimodal_understanding`** 与文生图工具 **`text2img-drawer`**（全仓无任何占位符与“宿主内置”残留表述） |
| **旧版个人安装** | 安装位置和个人工具绑定仅适用于原开发机。V4 新机按本文开头初始化。 |

### 覆盖的 8 大核心企业场景 + 长尾自定义
1. `01_external_recruitment`（外部招聘）
2. `02_internal_recruitment`（内部招聘）
3. `03_event_agenda`（活动议程）
4. `04_invitation`（商务邀请函）
5. `05_training_promo`（培训宣传）
6. `06_product_launch`（产品上线）
7. `07_security_compliance`（安全合规）
8. `08_event_recruitment`（活动招募）
- 另支持 `custom` 长尾场景（战报喜报、行政通知、社团活动、节日祝福等），直接复用分支 A（6 套构图原型）或分支 B（乐高积木）+ 120 张无字底图跨场景匹配。

---

## 2. 核心架构与运行路由（最新版定型）

采用 **“大模型只产结构化 JSON → Python 确定性引擎编译自包含 HTML → 本机 Edge/Chrome `@2x` 离屏出图 → 5 维 DOM 硬检 + 多模态视觉终检”** 流水线：

1. **前置门禁（极模糊输入一次性追问）**：首次制图时，若缺少主题、时间、地点、岗位或核心内容等硬事实，**严禁脑补虚构**，对照 `references/copywriting-rules.md` 一次性简洁追问 3~4 项核心信息后再出图；核心事实齐全仅缺次要项时，不阻塞出图，随选版图顺带确认。
2. **分支 A（默认主路 · 6 大画廊级构图原型）**：常规 `9:16` 竖版且核心条目 `≤ 4` 条 → 默认调用 `multi_variant.py --hero-rows 2` 输出 `2×3` 选版矩阵图 `variants_picker.png`（回复「看底图」0 秒直出本场景 15 图编号总览 `heroes_sheet.jpg`）→ 用户选定后通过 `patch_poster.py init` + `layout_archetypes.py` 编译落盘。
3. **分支 B（专业扩展 · 多画幅乐高积木引擎）**：满足以下任一硬条件时自动路由至 `compose_blocks.py`：
   - 条目 **`> 4` 条**（自动开启 `auto_long: true` 防截断）；
   - **非 `9:16` 画幅**（`3:4`、`16:9`、`1:1`、`2.35:1`）；
   - 包含**用户上传的 1~6 张奖品/礼品/活动实拍图**（`media_gallery` 柔白橱窗防裁切，零破坏 6 套原型）；
   - 包含**复杂结构化积木**（`kpi_wall`、`comparison`、`svg_bar_chart`、`guest_wall`、`process_steps`、`quote_callout`）。
4. **分支 C（三引擎统一多轮锁版微调）**：会话目录存在 `poster_state.json` 且用户提局部修改时，直接走 `patch_poster.py`（自动按 `state["engine"]` 路由回 `archetype` / `compose` / `template`），锁底图锁版式 `<2s` 重出，支持 `patch-text`、`patch-style`（含 `--archetype` 换构图与 `--brand` / `--brand-logo` 套用 7 大品牌 VI）、`patch-qr`（网址转码 / 上传二维码图 / 关闭）与 `rollback`。
5. **双重质检与优雅降级**：必跑 `render_and_inspect.py` 5 维 DOM/寡字硬检；通过后调用 `multimodal_understanding` 核查 4 项视觉红线（`Max Retry <= 2`；纯改少量文字或未启用多模态工具时以 5 维硬检为准直接交付）。

---

## 3. 铁律、约束与用户审美偏好（务必遵守）

### 3.1 架构与安全红线
1. **全集团多事业部中立原则**：**严禁**默认硬编码 `"大数据管理部"`、`"AI研发中心"`、`"BYD"` 抬头；**严禁**虚构假二维码或联系方式（`qrcode.enabled` 默认 `false`，仅在用户提供链接或二维码图片时开启）。
2. **Opt-In 品牌 VI 原则**：7 大品牌官方色板（`use_brand_palette`）与矢量 SVG Logo（`use_brand_logo`）为纯增量开关，默认不接管配色，仅在用户明确要求时开启。
3. **100% 纯离线 / 零外网请求**：生成的 HTML 与离线文档禁止任何 `http/https` 外链；`render_and_inspect.py` 强制拦截外网请求。
4. **淘汰无配图纯前端模板**：默认必须配离线无字底图，已从 `examples/` 移除 8 张纯前端无图示例。
5. **字体自动选择逻辑冻结**：用户明确指示「字体这块先保持现状不再改动」，除非用户再次显式提出，否则不要修改字体自动路由规则或给 `patch_poster.py` 加 `--font`。
6. **密钥隔离**：任何 API Key（如本机 `seedream-5-5` MCP 的 `ARK_API_KEY`）严禁提交到 Git 仓库。
7. **Windows Git 代理坑**：本机全局 git 配置了失效代理 `http://127.0.0.1:7890`，执行任何远端 Git 操作时**必须**带 `-c http.proxy= -c https.proxy=`：
   ```powershell
   git -c http.proxy= -c https.proxy= push origin main
   ```
8. **GitHub CDN 图片缓存坑**：覆盖 `examples/` 下同名 PNG 后需递增 `examples/README.md` 中的 `?raw=true&v=N` 破缓存（单图当前 `v=5`，合集图 `v=3`）。

### 3.2 用户审美偏好
- 强烈偏好 **明亮、通透、现代、杂志编辑感、阳光建筑、陶瓷/玻璃静物、扁平插画、温润丝绸、新中式水墨**；
- 排斥暗黑赛博风、宽色块侧边栏分屏（`split_asymmetric` 已永久移除）以及底部大面积空白（已全部通过 `flex: 1` 消除）。

---

## 4. 仓库结构与最新资产规模

### 4.1 核心文档
| 路径 | 职责说明 |
|---|---|
| `SKILL.md` | 核心 Skill 指令（已绑定 `multimodal_understanding` 与 `text2img-drawer`，含极模糊追问门禁、2×3 选版矩阵、分支 A/B/C 完整闭环） |
| `README.md` | 仓库总入口与快速集成说明 |
| `docs/SKILL_GUIDE.html` | **全新重构的暖白杂志风纯离线交互式图文指南**（四泳道矢量流程图 + 交互式场景路由模拟器 + 6 原型 SVG 线框图鉴 + 0 外链） |
| `docs/TEST_CASES.md` | **12 条企业办公端到端测试集**（覆盖追问门禁、8 大场景、长图、多画幅、用户奖品附图、上传二维码、品牌 VI、实时生图与多轮微调 + 5 维验收打分表） |
| `docs/DEPLOYMENT_GUIDE.md` | 内网部署与验收清单 |
| `docs/SKILL_GUIDE.md` / `docs/ARCHITECTURE_DESIGN.md` | Markdown 版原理讲解与架构设计总纲 |
| `references/` | `copywriting-rules.md`、`lego-blocks-spec.md`、`hybrid-ai-visual-spec.md`、`pure-frontend-craft.md` |

### 4.2 核心脚本（`scripts/`）
| 脚本 | 核心能力 |
|---|---|
| `layout_archetypes.py` | 6 大画廊级构图原型（`full_bleed_overlay`、`editorial_magazine`、`vertical_oriental`、`mega_number`、`diagonal_kinetic`、`ceremonial_center`），支持 Opt-In 品牌 SVG 与上传二维码图片 |
| `multi_variant.py` | 支持 `--hero-rows 2`（2 底图 × 3 构图 = 2×3 矩阵）、`--count 6` / `--count 3` 选版拼图 |
| `compose_blocks.py` | 5 大画幅 × 11 大乐高积木（含新增 `media_gallery` 1~6 张奖品/实拍图橱窗、双模式二维码、双向字段别名兼容、`full_bleed_top` 零死白） |
| `patch_poster.py` | 三引擎统一增量微调与历史版本回滚（`archetype` / `compose` / `template`） |
| `build_hero_sheets.py` | 生成 8 大场景 3×5（15 图）编号速览表 `heroes_sheet.jpg` |
| `brand_vi.py` | 7 大集团子品牌 Opt-In 标准色板与深浅双底色矢量 SVG Logo 渲染器 |
| `color_extractor.py` | `<30ms` 离线底图自动取色（WCAG AA）+ `<20ms` 文字安全留白区检测 |
| `font_loader.py` | 8 套本地 WOFF2/TTF 商用免费字体 `@font-face` 与 CSS 变量注入器（已移除优设标题黑，`--font-impact` 兼容回退思源黑体） |
| `render_and_inspect.py` | 本机 Edge/Chrome 离屏 `@2x` 渲染 + 外网拦截 + 5 维 DOM/中文单字寡行硬检 |
| `make_qrcode.py` | 纯 Python 零三方依赖离线矢量 SVG 二维码生成器 |
| `render_template.py` | 传统参数化模板引擎（已修复重复 `:root` 覆盖本地字体的 bug，保留供 `patch_poster.py` 向后兼容） |

### 4.3 离线资产与示例库
| 目录 | 当前规模 |
|---|---|
| `assets/curated_heroes/` | **120 张**离线无字底图（8 场景 × 15 风格，版本 `v2.4.0-bright-120`）+ 8 张 3×5 编号速览表 `heroes_sheet.jpg` + 质检全景墙 |
| `assets/fonts/` | **8 套**离线免费商用字体（`NotoSansSC` 与 `NotoSerifSC` 已做 7,599 常用汉字 WOFF2 子集瘦身；含思源黑/宋、得意黑、Barlow Condensed、霞鹜文楷、马善政毛笔楷书、站酷庆科黄油体、汇文明朝体） |
| `assets/brands/` | **7 大品牌**（`byd`、`denza`、`yangwang`、`fangchengbao`、`findreams`、`dynasty`、`ocean`）共 14 份浅/深双底色矢量 SVG Logo + WCAG 校准色板 |
| `examples/` | **32 张**全高定成品海报（8 场景 × 4，已移除 8 张无图纯前端示例）+ `examples/README.md` |

---

## 5. 本阶段已解决的关键问题与踩坑记录

1. **修复 `render_template.py` 字体静默失效 Bug（Commit `94aadc9`）**：原 `BASE_CSS` 中重复定义了 `:root` 覆盖了 `font_loader.py` 注入的 `--font-sans`/`--font-serif`，导致字体回退系统雅黑；已删除重复 `:root`，并通过 Playwright `document.fonts` 实测验证 `BYDEnterpriseSans` 及全部 `9/9` 本地字体均为 `loaded`。
2. **中文字体 WOFF2 无损子集瘦身（Commit `94aadc9` / `b656435`）**：`NotoSansSC`（16.95→3.53 MB）与 `NotoSerifSC`（23.96→4.93 MB）保留 7,599 常用汉字转静态 WOFF2，并新增 5 套高颜值免费商用 WOFF2 字体。
3. **彻底消除剩余底部死白（Commit `ebaf69c`）**：修复 `compose_blocks.py` 中 `full_bleed_top` 及 `render_template.py` 稀疏列表的底部留白，全量改为 `flex: 1` 流式撑满。
4. **BYD / 王朝 / 海洋 SVG Logo `viewBox` 与反色修复（Commit `36a2a77` / `1c6d283`）**：补齐 `byd` SVG `viewBox="0 0 1920 480"` 并修正深浅双底色填充，7 大品牌全量通过 `test_brand_vi_optin.py`。
5. **支持用户奖品实拍图与上传现成二维码（Commit `2e8c245`）**：在 `compose_blocks.py` 新增 `media_gallery` 积木（零破坏 6 套原型），并在三套引擎与 `patch_poster.py` 中全面打通 `qrcode.image_path`（白底圆角 `object-fit: contain` 防裁切）。
6. **未跟踪本地文件说明**：工作区内 `tests/run_v2_visual_showcase.py`、`byd-ppt-maker/`、`PPT制作skill/` 为本地临时或并行项目文件，提交海报 Skill 改动时请勿误 `git add`。

---

## 6. 全量回归验证命令清单

在 `d:\04_个人\海报制作skill` 目录下运行以下测试套件（均已实测全绿 PASS）：

```powershell
# 1. 视觉优化 1-5 回归测试（6/6 PASS）
python tests/test_phase1_5_upgrades.py

# 2. 离线视觉素材包与混排回归测试（5/5 PASS）
python tests/test_phase2_visual_pack.py

# 3. 6 套构图原型 + 选版矩阵回归测试（6/6 + 3-up PASS）
python tests/test_step2_archetypes_and_variants.py

# 4. 7 大品牌 Opt-In VI 与双底色 SVG Logo 测试（7/7 PASS）
python tests/test_brand_vi_optin.py

# 5. 三引擎统一 Patch 微调测试（6/6 PASS）
python tests/test_patch_multi_engine.py

# 6. 用户奖品实拍图 + 上传二维码截图测试（2/2 PASS）
python tests/test_user_media_and_qr.py

# 7. 8 套本地 WOFF2/TTF 字体真实加载校验（3/3 PASS，8/8 loaded）
python tests/test_fonts_verified.py

# 8. 全链路端到端测试（4/4 Suites PASS，含内部工具名校验）
python tests/run_e2e_suite.py
```

---

## 7. 下一步建议（Next Steps）

1. **真实办公端到端验收**：新开会话对照 [docs/TEST_CASES.md](TEST_CASES.md) 逐条实测 12 条办公场景用例（追问门禁、看底图、多轮微调、长图、多画幅、附图+二维码、品牌 VI、实时生图等）。
2. **公司内网桌面端正式发包**：从 GitHub 拉取最新 `main`（已直接绑定 `multimodal_understanding` 与 `text2img-drawer`），按 [docs/DEPLOYMENT_GUIDE.md](DEPLOYMENT_GUIDE.md) 核对内网聊天框 Markdown 图片路径格式并打包离线 Playwright Wheel 即可上线。
3. **可选后续增强**：20 用例 VLM 审美盲测基准、轻量离线 SVG 图标库等（按业务反馈排期）。

---

## 8. 新会话快速启动指令

> 请先阅读 `docs/HANDOFF.md` 了解 `byd-poster-maker` 的最新架构、双环境配置、资产规模与红线约束，然后我们继续推进【填写具体任务，例如：按 `docs/TEST_CASES.md` 执行 12 条办公用例验收 / 打包内网部署包 / 新增某场景定制功能】。
