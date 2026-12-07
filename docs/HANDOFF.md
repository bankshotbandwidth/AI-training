# 项目交接文档（Handoff Guide）— `byd-poster-maker` 企业级海报制作 Skill

> **文档目的**：供新开会话的 AI Agent 或研发同学在 2 分钟内完整接手本项目，无需回翻历史长对话即可直接开展后续迭代、验收或内网部署。
> **最后更新**：2026-12-07 | **当前 Git 基线**：`main` @ `9fb0598`（已同步至远端）

---

## 1. 项目定位与环境背景

| 项目 | 说明 |
|---|---|
| **项目名称** | `byd-poster-maker`（企业级离线海报制作 Skill） |
| **业务归属** | 比亚迪（BYD）大数据管理部 — AI 团队（中台能力），面向全集团所有事业部（王朝、海洋、腾势、方程豹、仰望、弗迪、研究院、供应链、审计监察、工会等） |
| **目标运行环境** | 公司内部桌面端 Agent，运行于 **纯企业内网 / 离线本地 PC 环境**（无公网访问权限） |
| **本地工作区** | `d:\04_个人\海报制作skill` |
| **GitHub 仓库** | `https://github.com/bankshotbandwidth/AI-training`（分支 `main`） |
| **宿主内网多模态能力** | 内网桌面端宿主自带视觉质检（`Qwen-VL`）与生图（`Qwen-Image 2.1`），在 `SKILL.md` 中通过占位符 `{{TOOL_VLM_INSPECT}}` 与 `{{TOOL_IMAGE_GENERATE}}` 解耦 |

### 覆盖的 8 大核心企业场景 + 长尾自定义
1. `01_external_recruitment`（外部招聘）
2. `02_internal_recruitment`（内部招聘 / 内部活水）
3. `03_event_agenda`（活动议程）
4. `04_invitation`（商务邀请函）
5. `05_training_promo`（培训宣传）
6. `06_product_launch`（产品上线）
7. `07_security_compliance`（安全合规）
8. `08_event_recruitment`（活动招募）
- 另支持 `custom` 长尾场景：通过乐高积木引擎、6 套精选构图原型或自由前端代码生成满足。

---

## 2. 铁律、约束与用户审美偏好（务必遵守）

### 2.1 架构与安全红线
1. **全集团多事业部中立原则**：任何模板、脚本或生成海报中，**严禁**硬编码 `"大数据管理部"`、`"AI研发中心"`、`"BYD"` 默认抬头，或虚构假二维码/假联系方式；必须以用户实际输入为准。
2. **100% 纯离线 / 零外网请求**：生成的海报 HTML 与离线文档禁止包含任何外部 HTTP/HTTPS CDN 链接；渲染脚本 `render_and_inspect.py` 会严格拦截外部请求；字体全部走本地 `assets/fonts/`，二维码走纯 Python 离线 `make_qrcode.py`。
3. **保留宿主工具占位符**：`SKILL.md` 中必须保留 `{{TOOL_VLM_INSPECT}}` 和 `{{TOOL_IMAGE_GENERATE}}` 占位符，不要在 `scripts/` 中编写写死外部 HTTP API 的调用脚本。
4. **密钥隔离**：任何 API Key（如本地测试用的 `ARK_API_KEY`）严禁提交到 Git 仓库。
5. **Windows Git 代理坑**：本机全局 git 配置了失效代理 `http://127.0.0.1:7890`，执行任何远端 Git 操作（`push`/`pull`/`fetch`）时，**必须**带上 `-c http.proxy= -c https.proxy=`：
   ```powershell
   git -c http.proxy= -c https.proxy= push origin main
   ```
6. **GitHub CDN 图片缓存坑**：覆盖同名 PNG 推送到 GitHub 后，Markdown 预览会被 CDN 缓存旧图，需递增链接中的 `?raw=true&v=N` 破缓存（当前已用到 `v=3`）。

### 2.2 用户明确表达的审美与业务偏好
- **画面风格**：强烈偏好 **明亮、通透、现代、杂志编辑感、阳光建筑、陶瓷/玻璃静物、扁平插画、温润丝绸、新中式水墨**；**排斥暗黑赛博/重度深色科幻风**。
- **版式红线**：用户明确不喜欢宽色块侧边栏分屏，已彻底移除 `split_asymmetric` 原型，保留其余 6 套构图原型。
- **底部留白红线**：用户明确指出海报底部不应出现大面积空白；现已通过主视觉容器 `flex: 1` 自适应撑满彻底消除。
- **真实业务诉求**：
  - 招聘类海报经常包含 **多岗位列表（如 6 个及以上岗位）**，需依赖 `--auto-long` 自动拉长画布并保持紧凑节奏；
  - 多种场景需要 **二维码**（同时支持「网址转离线矢量 SVG」与「用户上传现成二维码图片」两种模式）。

---

## 3. 仓库结构与核心模块全景

### 3.1 顶层与文档目录
| 路径 | 职责说明 |
|---|---|
| `SKILL.md` | 核心 Skill 指令（5 步 SOP、多事业部中立规范、Way A Markdown 图片直出、80 图素材池、6 套构图原型、3 方案选版流程） |
| `README.md` | 仓库总入口，链接示例画廊、部署指南与使用说明书 |
| `docs/DEPLOYMENT_GUIDE.md` | 白话版内网部署指南（明确上线前必改的 3 处配置、60MB 打包清单、离线 Playwright Wheel 说明、5 步验收清单） |
| `docs/SKILL_GUIDE.md` / `docs/SKILL_GUIDE.html` | 面向业务与研发的白话版 Skill 流程说明书（离线 HTML，0 外链、0 JS 报错） |
| `docs/ARCHITECTURE_DESIGN.md` | 架构设计总纲 |
| `docs/HANDOFF.md` | 本文档（跨会话交接文档） |
| `references/` | 4 份设计规范：`pure-frontend-craft.md`、`copywriting-rules.md`、`lego-blocks-spec.md`、`hybrid-ai-visual-spec.md` |

### 3.2 核心运行脚本（`scripts/`）
| 脚本 | 核心能力 |
|---|---|
| `scripts/render_template.py` | 8 大场景参数化 HTML 模板引擎；支持字段别名兼容（`scenario_id`/`scenario`、`kicker`/`eyebrow`、`tags`/`meta_tags`、`qrcode.value`/`url`）、海报级自适应主标题字号（`88~120px`）、`flex-start` + `margin-top: auto` 底部吸附、`palt` 中文标点挤压、可选底纹 `bg_pattern` |
| `scripts/compose_blocks.py` | 5 种画幅（`9:16`, `3:4`, `16:9`, `1:1`, `2.35:1`）× 10 种乐高积木引擎；已落地视觉优化 1–5（节奏、90~124px 标题、72px 等宽 KPI 数字、`title_highlight`、`title_font`、`bg_pattern`、4 种页脚模式 `minimal_line`/`tinted_card`/`accent_band`/`solid_dark`、`full_bleed_top`、`auto_palette`、`framed_cutout` `flex: 1` 撑满） |
| `scripts/layout_archetypes.py` | **6 套大厂画廊级构图原型**：`full_bleed_overlay`（整版出血压字）、`editorial_magazine`（杂志编辑风）、`vertical_oriental`（新中式竖排诗意）、`mega_number`（巨型数字冲击）、`diagonal_kinetic`（斜切动感赛事）、`ceremonial_center`（居中仪式感画框）；全部采用 `flex: 1` 视觉容器实现零底部死白 |
| `scripts/multi_variant.py` | **3 方案自动并行出图**：输入 1 份 brief JSON，自动渲染 3 套不同构图原型并过 5D DOM 质检，拼接带编号的 `variants_picker.png` 供用户一键挑选或 VLM 对比择优 |
| `scripts/color_extractor.py` | **100% 离线视觉分析模块**（基于 Pillow）：① `extract_palette_from_image`（`<30ms`，提取主色/点缀色并自动满足 WCAG AA `≥4.6:1` 对比度）；② `detect_safe_text_zone`（`<20ms`，基于边缘方差检测图像最干净的上下负空间，输出文字安全区与蒙版建议） |
| `scripts/render_and_inspect.py` | 本地 Edge/Chrome 自动探测 + 严格外网拦截 + `@2x` 高清截图 + `--auto-long` 长图自适应 + **5D DOM 与中文单字孤儿换行硬校验（`0 Error / 0 Warning`）** |
| `scripts/patch_poster.py` | 有状态微调引擎（维护 `poster_state.json`）：支持 `init`、`patch-text`、`patch-style`、`patch-qr`、`rollback` |
| `scripts/make_qrcode.py` | 零外部依赖纯 Python ISO 二维码 SVG 生成器 |
| `scripts/font_loader.py` | 离线 `@font-face` 字体注入器，自动读取 `assets/fonts/` |
| `scripts/rebuild_6grid_pickers.py` | 批量重生成 8 大场景的 6 宫格真实海报编号选版卡（`template_library/*/picker.png`） |
| `scripts/render_library.py` / `finalize_library.py` / `inline_templates.py` | 模板库批量构建与内联工具 |

### 3.3 离线视觉与成品资产
| 目录 | 规模与内容 |
|---|---|
| `assets/fonts/` | 4 套 SIL OFL 1.1 商用免费离线字体：`SmileySans-Oblique.woff2`、`NotoSansSC-Variable.ttf`、`NotoSerifSC-Variable.ttf`、`BarlowCondensed-Bold.ttf` |
| `assets/curated_heroes/` | **80 张高质量离线配图**（8 场景 × 10 风格，`21.36 MB`，版本 `v2.3.0-bright-80`，明亮通透去科幻化）+ `manifest.json` + 预览墙 `00_curated_heroes_40_wall.png` / `00_curated_heroes_new40_bright_wall.png` |
| `template_library/` | 8 大场景的模板配置与 6 宫格实景选版图 `picker.png` |
| `examples/` | **40 张成品海报画廊**（每场景 5 张，涵盖纯前端、9:16 竖屏、3:4 卡片、16:9 大屏、6 岗位长图、含/不含二维码，全部 `0 Error / 0 Warning`）+ 新版 6 原型总览图 `00_archetypes_7_showcase.png` + 3 方案选版演示图 `00_multi_variant_3up_demo.png` + `examples/README.md` |

### 3.4 本地已安装的辅助 MCP（未入库，仅供当前开发机生图）
- **服务名**：`seedream-5-5`（后端模型 `doubao-seedream-5-5-261028`，暴露 `generate_image` 与 `batch_generate_images`）
- **脚本路径**：`C:\Users\Administrator\.gemini\mcp-servers\seedream-mcp\server.py`
- **全局配置**：`C:\Users\Administrator\.gemini\config\mcp_config.json`（含 `ARK_API_KEY`，严格处于 Git 仓库之外）

---

## 4. 关键技术演进与已踩坑记录（避免重复踩坑）

1. **视觉上限优化 1–5（Commit `e1c42b2`）**：
   - 打破均分松散感（`flex-start` 垂直节奏 + `margin-top: auto` 页脚）；
   - 标题拉升至海报级比例（`88~124px`），引入 `title_highlight` 与字重对比；
   - 去模板化（4 种页脚样式 + 可选网格/圆点底纹 + 衬线/艺术字切换）；
   - 启用 `font-feature-settings: "palt"` 优化中文全角标点挤压；
   - 引入 `color_extractor.py` 实现「图色联动」离线智能取色。
2. **6 套精选构图原型 + 3 方案选版（Commit `b0f9647` → `a4503e0`）**：
   - 新增 `layout_archetypes.py`、`detect_safe_text_zone` 与 `multi_variant.py`；
   - 按用户反馈移除 `split_asymmetric`，保留 6 套精选构图。
3. **彻底根治底部大面积空白（Commit `9fb0598`）**：
   - **根因**：`1920px` 高度画布从 `space-between` 改为 `flex-start` 后，当文本内容较少时，多余垂直空间会全部堆积在页脚上方形成死白。
   - **解法**：将 `layout_archetypes.py` 所有非满屏原型的主视觉框以及 `compose_blocks.py` 的 `framed_cutout` 改为 `flex: 1; min-height: ...; position: relative;` 配合内部 `<img>` `position: absolute; inset: 0; width: 100%; height: 100%; object-fit: cover;`，让视觉图自然延展吸收剩余高度，底部死白彻底归零。
4. **中文孤儿字换行硬校验（`CHINESE_ORPHAN_WRAP`）**：
   - `render_and_inspect.py` 会检测标题或重点行末尾是否只剩 1 个孤立汉字，触发 Warning 时需微调文案长度或断行。
5. **未跟踪临时文件**：
   - `tests/run_v2_visual_showcase.py` 是本地临时对比脚本（含本机 artifact 路径），故意未提交 Git，后续可按需清理。

---

## 5. 回归验证命令清单

在 `d:\04_个人\海报制作skill` 目录下运行以下测试套件（截至 `9fb0598` 全部 PASS，`0 Error / 0 Warning`）：

```powershell
# 1. 视觉优化 1-5 回归测试（6/6 PASS）
python tests/test_phase1_5_upgrades.py

# 2. 80 图视觉素材包与混排回归测试（5/5 PASS）
python tests/test_phase2_visual_pack.py

# 3. 6 套构图原型 + 3 方案选版回归测试（6/6 + 3-up PASS）
python tests/test_step2_archetypes_and_variants.py

# 4. 端到端全链路测试（4/4 Suites PASS）
python tests/run_e2e_suite.py
```

---

## 6. 下一步待办路线图（Next Steps）

当前所有已确认需求均已完成并推送至 `main`。后续推荐按优先级推进：

1. **【已完成】用新版引擎批量刷新 `examples/` 下 40 张单图成品**
   - 已新增可复现构建脚本 `scripts/rebuild_examples_40.py`，用最新的「优化 1–5 + 6 大构图原型 + `flex: 1` 零死白 + 离线自动取色」引擎全量重渲 40 张示例图（全部 `40/40 PASS`，`0 Error / 0 Warning`），补齐了 `compose_blocks.py` 字段别名兼容，并更新 `examples/README.md` 的 `?raw=true&v=4` 缓存参数推送至 GitHub。
2. **【视觉上限进阶】此前规划的后续优化项（按需开启）**
   - **【已完成】企业品牌 VI & 双色矢量 Logo 资产库（纯增量、默认不接管 Opt-In）**：已沉淀 `assets/brands/brands.json` + 7 大品牌（`byd`、`denza`、`yangwang`、`fangchengbao`、`findreams`、`dynasty`、`ocean`）共 14 份浅/深双底色官方矢量 SVG Logo 与 WCAG 校准品牌色板，通过 `scripts/brand_vi.py` 增量接入三套引擎与 `patch_poster.py`（仅显式启用 `use_brand_logo` / `use_brand_palette` 或 `--brand` / `--brand-logo` 时生效，对现有海报 0 破坏）。
   - **VLM 审美评审清单 + 20 用例盲测基准**：在 `tests/` 落地 20 个真实企业场景的自动化 A/B 视觉评测集，量化每次引擎改动的审美提升。
   - **高阶细节增强**：离线轻量 SVG 图标库（替代单调圆点列表）、AI 艺术字主标题（搭配 VLM OCR 零错字校验）。
3. **【内网生产上线】宿主桌面端集成**
   - 按 `docs/DEPLOYMENT_GUIDE.md` 完成 3 项必改配置（替换 `{{TOOL_VLM_INSPECT}}` / `{{TOOL_IMAGE_GENERATE}}`、确认内网 Markdown 图片路径格式、打包离线 Playwright Wheel）并过 5 步验收清单。

---

## 7. 新会话快速启动指令

在新开的会话中，直接向 Agent 发送如下提示即可无缝接续：

> 请先阅读 `docs/HANDOFF.md` 了解 `byd-poster-maker` 项目的当前状态、架构约束与最新基线，然后我们继续推进【填写你的下一项任务，例如：批量刷新 examples/ 下的 40 张示例海报 / 搭建企业 VI Logo 库 / 进行内网部署打包】。
