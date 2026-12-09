# AGENTS.md — `byd-poster-maker` 开发与桌面智能体体验优化指南

> 本文档为所有在本仓库协作的 AI Coding Agent 与研发同学提供统一的上下文、红线约束、验证标准与 Git 提交规范。

---

## 1. 项目定位与当前阶段目标

- **归属部门**：比亚迪大数据中台管理部门
- **项目名称**：`byd-poster-maker`（企业级纯内网离线办公海报制作 Skill）
- **服务对象**：全集团各事业部及子品牌（王朝、海洋、腾势、方程豹、仰望、弗迪、研究院、职能部门等）的通用中台能力
- **目标宿主**：公司内部桌面智能体（参考/基于 **DeerFlow** 架构，具备多轮会话工作区、工具调用与前端 Markdown 渲染能力）
- **GitHub 仓库**：`https://github.com/bankshotbandwidth/AI-training`（默认分支 `main`）
- **当前阶段核心目标**：
  面向内部桌面智能体真实使用场景，**持续优化端到端交互体验、指令遵从度、跨平台稳定性、渲染与排版质量**，并以小步高频的方式验证并提交至 GitHub，支撑内部桌面端拉取更新与实测调优。

---

## 2. 核心架构与目录速查

核心执行链路：
**大模型输出结构化 JSON → Python 确定性引擎编译自包含 HTML → 本机/容器 Edge/Chrome/Chromium 离屏 `@2x` 渲染 → 6 维 DOM/寡字/防重硬检 → 多模态视觉终检 → 三引擎统一 Patch 状态机多轮无损微调**

| 路径 | 职责说明 |
| :--- | :--- |
| `SKILL.md` | **核心 Agent Skill 指令**（直接面向内部桌面智能体 LLM 执行） |
| `references/brief-example.json` | `archetype` / `compose` 标准 JSON 字段示范（防止模型猜字段） |
| `references/copywriting-rules.md` | 8 大场景文案预算与极模糊输入一次性追问清单 |
| `references/lego-blocks-spec.md` | 5 大画幅、11 大乐高积木（含 `media_gallery`）与参考图风格规范 |
| `references/hybrid-ai-visual-spec.md` | 防御式 AI 视窗与熔断降级规范 |
| `scripts/layout_archetypes.py` | 分支 A：6 大画廊级构图原型（常规 `9:16` 且条目 ≤ 4 条） |
| `scripts/multi_variant.py` | 首次出图 `2×3` 选版矩阵生成（`variants_picker.png`） |
| `scripts/compose_blocks.py` | 分支 B：多画幅 / 长列表（> 4 条）/ 复杂图表 / 用户奖品附图乐高引擎 |
| `scripts/patch_poster.py` | 分支 C：三引擎（`archetype` / `compose` / `template`）统一增量微调与回滚 |
| `scripts/render_and_inspect.py` | 离屏 `@2x` 渲染 + 外网拦截 + 6 维 DOM / 中文寡字 / 重复抬头硬检 |
| `scripts/color_extractor.py` | `<30ms` 离线底图自动取色（WCAG AA）+ 文字安全留白区检测 |
| `scripts/brand_vi.py` | 7 大子品牌 Opt-In 标准色板与深浅双底色矢量 SVG Logo |
| `scripts/font_loader.py` | 9 套本地免费商用 WOFF2 字体自动加载器 |
| `scripts/make_qrcode.py` | 零三方依赖纯 Python 离线矢量 SVG 二维码生成器 |
| `assets/curated_heroes/` | 120 张（8 场景 × 15 风格）离线无字底图 + `manifest.json` + 15 图速览墙 |
| `assets/fonts/` & `assets/brands/` | 9 套 WOFF2 商用免费字体；7 大品牌 14 份双底色矢量 SVG |
| `docs/HANDOFF.md` | 最新项目基线、踩坑记录与交接文档（接手任务前建议先读） |
| `docs/ISSUE_FIX_LOG.md` | 问题追踪与复盘日志（按 `ISS-001` 递增记录现象、根因、修复方案与时间） |
| `docs/DEPLOYMENT_GUIDE.md` | 内网桌面智能体部署集成与排障清单 |
| `docs/TEST_CASES.md` | 12 条企业办公真实端到端验收用例 |
| `tests/` | 自动化单元测试、跨平台护栏测试与全链路 E2E 套件 |

---

## 3. 内部桌面智能体（DeerFlow 架构）体验优化准则

在修改 `SKILL.md`、`references/` 或 `scripts/` 时，优先从真实内部员工在桌面智能体里的使用体验出发：

1. **指令防幻觉与强确定性**：
   - `SKILL.md` 中的流程、命令、字段名必须简洁、明确、无歧义；严禁放任大模型手写 HTML/CSS 拼排版。
   - 新增或调整脚本参数/JSON 字段时，**必须同步更新 `references/brief-example.json` 与 `SKILL.md`**，确保模型直接照抄填槽不出错。
2. **工具绑定与优雅降级**：
   - 本仓库（内网发行版）固定绑定内部工具名：**`multimodal_understanding`**（多模态视觉质检/择优）与 **`text2img-drawer`**（可选文生图增强）。
   - **严禁**引入占位符（如 `{{TOOL_...}}`）或本机私有开发工具/MCP 名称（如 `seedream-5-5`、`read_file`）。
   - 当上述视觉工具未启用或调用失败时，流程必须能无缝降级：底图回退 120 图离线池，质检以 6 维 DOM 硬检为准直接交付。
3. **跨平台与沙箱兼容（Windows 开发 ↔ Linux/Docker 桌面端运行）**：
   - 脚本与指令需同时兼容 Windows（`python`、Edge/Chrome）与 Linux/macOS 容器沙箱（`python3`、Chromium、字体与路径正斜杠）。
   - 不强依赖非必要系统字体或外网资源；拼图/渲染等路径具备兜底回退机制（参考 `tests/test_cross_platform_and_guardrails.py`）。
4. **交互闭环与多轮体验**：
   - 保护好 3 个关键体验门禁：**极模糊输入一次性追问门禁**（不瞎编时间地点）、**首次出图选版门禁**（先出 `2×3` 选版矩阵，除非用户明确要求跳过）、**多轮无损微调**（检测同一会话 `poster_state.json` 走 `patch_poster.py`，严禁改几个字就推翻重画）。
   - 注意聊天框 Markdown 图片展示路径兼容性，避免出现裂图或越权目录读取失败。
5. **响应速度意识**：
   - 保持离线取色 `<30ms`、增量 Patch `<2s`、看底图速览墙 `0s` 直出；避免在常规路径引入不必要的重计算或冗余渲染。

---

## 4. 不可违背的业务与技术红线（Hard Rules）

1. **全集团去部门化**：严禁在默认模板、示例或生成逻辑中硬编码「大数据中台管理部」「大数据管理部」「AI 研发中心」或默认「BYD」抬头；`brand_mark` 与 `org_name` 必须严格来自用户输入，未提及则留空自动隐藏。
2. **二维码默认关闭**：`qrcode.enabled` 默认为 `false`，仅当用户提供真实链接或上传二维码图片时开启，绝不虚构假二维码或联系方式。
3. **品牌 VI 纯增量（Opt-In）**：7 大品牌官方色板与矢量 SVG Logo 默认关闭，优先使用 `color_extractor.py` 离线底图自动取色；仅在用户明确要求时开启。
4. **100% 纯内网离线**：生成的所有 HTML、文档与资源严禁包含任何 `http/https` 外链（CDN、Google Fonts、外链图片等）；`render_and_inspect.py` 外网拦截必须保持生效。
5. **默认必须配底图**：淘汰无配图纯前端硬排版，默认从 120 张无字底图池匹配。
6. **审美基调约束**：坚持明亮、通透、现代杂志编辑感、阳光建筑、陶瓷/玻璃静物、扁平插画、温润丝绸、新中式水墨风格；避免暗黑赛博风、宽色块侧边栏分屏，保持 `flex: 1` 零底部死白。
7. **字体路由逻辑冻结**：除非用户显式要求，**不要修改**字体自动选择路由规则，也不要给 `patch_poster.py` 增加 `--font` 参数。
8. **安全与隐私红线**：严禁将任何 API Key、Token、内网私有地址、未脱敏真实业务数据或员工隐私信息写入代码、文档或提交至 GitHub。

---

## 5. 开发与修改后验证规范

修改 `scripts/`、`SKILL.md`、`references/` 或 `assets/` 后，提交前必须在本地运行受影响的测试套件；涉及核心引擎或指令改动时，建议全量回归（Windows PowerShell）：

```powershell
# 核心引擎与跨平台护栏（必跑）
python tests/test_cross_platform_and_guardrails.py
python tests/test_step2_archetypes_and_variants.py
python tests/test_patch_multi_engine.py
python tests/run_e2e_suite.py

# 按改动范围补充回归
python tests/test_phase1_5_upgrades.py
python tests/test_phase2_visual_pack.py
python tests/test_brand_vi_optin.py
python tests/test_user_media_and_qr.py
python tests/test_fonts_verified.py
```

- **核查 `SKILL.md` 规范**：确认无 `{{TOOL_`，确认工具名为 `multimodal_understanding` 与 `text2img-drawer`。
- **更新成品示例图时**：若覆盖了 `examples/` 下同名 PNG，需同步递增 `examples/README.md` 中的 `?raw=true&v=N` 参数以破除 GitHub CDN 缓存。

---

## 6. SkillHub 分发包打包规范（每次推送 GitHub 同步更新）

为方便研发同学从 GitHub 拉取后直接上传至内部 **SkillHub**，每次涉及运行时文件（`SKILL.md`、`references/`、`scripts/`、`assets/`）的改动准备推送 GitHub 时，**必须同步重新生成精简版 Skill 压缩包 `dist/byd-poster-maker.zip` 并一并提交推送**（仅修改 `docs/`、`tests/`、`AGENTS.md` 等非运行时文件时可按需跳过）。

1. **体积硬红线**：压缩包必须严格 **`< 100 MB`**（内部 SkillHub 上传上限 100 MB，亦满足 GitHub 单文件上限；按下方白名单裁剪压缩后实测约 **54~60 MB**）。
2. **包内目录结构**：压缩包顶层包含 `byd-poster-maker/` 目录（解压即用，`byd-poster-maker/SKILL.md` 位于首层）。
3. **白名单（仅保留运行时必需文件）**：
   - `SKILL.md`
   - `references/`（全部参考规范与 `brief-example.json`）
   - `scripts/` 中的运行时脚本：`layout_archetypes.py`、`multi_variant.py`、`compose_blocks.py`、`patch_poster.py`、`render_and_inspect.py`、`color_extractor.py`、`brand_vi.py`、`font_loader.py`、`make_qrcode.py`、`render_template.py`（兼容旧状态回滚）
   - `assets/fonts/`、`assets/brands/`、`assets/css/`
   - `assets/curated_heroes/manifest.json` 及 `assets/curated_heroes/01_*` ~ `08_*`（120 张离线底图 + 8 张 `heroes_sheet.jpg`）
4. **必须剔除的非运行文件**：
   - `examples/`（~103 MB，成品展示图，运行无需）
   - `template_library/`（~60 MB，历史旧模板库，当前运行链路不依赖）
   - `docs/`、`tests/`、`dist/`、`README.md`、`AGENTS.md`、`.git/`、`.gitignore`
   - 运行时临时目录：`workspace/`、`output/`、`templates/`、`assets/ai_heroes/`、`assets/qrcodes/`
   - 底图质检墙与草稿：`assets/curated_heroes/00_curated_heroes_*_wall.*`、`assets/curated_heroes/remaining_27_prompts.json`
   - 维护脚本与缓存：`scripts/rebuild_*.py`、`scripts/finalize_library.py`、`scripts/inline_templates.py`、`scripts/render_library.py`、`scripts/build_hero_sheets.py`，以及所有 `__pycache__/`、`*.pyc`、`.DS_Store`、`Thumbs.db`
5. **打包后必检项**：
   - 校验 `dist/byd-poster-maker.zip` 体积严格 `< 100 MB`；
   - 校验包内关键入口存在（`byd-poster-maker/SKILL.md`、`byd-poster-maker/scripts/patch_poster.py`、`byd-poster-maker/assets/curated_heroes/manifest.json`）且不含 `examples/`、`template_library/`、`__pycache__/`；
   - 在推送后的回复中一并报告压缩包路径与实际体积（MB）。

---

## 7. Git 提交流程与高频推送规范

本阶段需要反复迭代并同步至 `https://github.com/bankshotbandwidth/AI-training`（`origin/main`），请严格遵守：

1. **精确暂存（严禁盲目 `git add .` / `git add -A`）**：
   - 先运行 `git status -s` 检查变更列表，**逐文件或按明确目录路径 `git add`**（含同步重打的 `dist/byd-poster-maker.zip`）。
   - **切勿误提交**本地临时调试脚本（如 `tests/run_v2_visual_showcase.py`）、运行时目录（`workspace/`、`output/`）或其他无关本地文件。
2. **Conventional Commits 提交信息**：
   - 格式：`<type>(<scope>): <简明描述>`，例如：
     - `fix(poster-skill): fix linux picker fallback and duplicate header check`
     - `feat(poster-skill): improve deerflow markdown image path handling`
     - `docs: update HANDOFF.md with latest baseline`
     - `test: add regression case for empty subtitle handling`
   - 保持单次提交职责清晰，便于在内部桌面智能体实测异常时快速 `git revert` 定位。
3. **Windows 本机代理绕过（必用）**：
   - 本机全局 Git 配置了失效代理 `http://127.0.0.1:7890`，**所有远端 Git 操作（`push` / `pull` / `fetch`）必须显式清空代理参数**：
     ```powershell
     git -c http.proxy= -c https.proxy= pull --rebase origin main
     git -c http.proxy= -c https.proxy= push origin main
     ```
   - 推送完成后，核对 `git status -s` 与最新 commit hash，并在回复中明确告知用户已推送的 commit 与验证结果。
4. **问题追踪与复盘强制记录（每次修复必更新）**：
   - 后续每次修复问题并准备推送 GitHub 前，**必须同步更新 `docs/ISSUE_FIX_LOG.md`**，按 `ISS-001`、`ISS-002`… 递增记录：发现日期、修复时间、问题分类、现象、根因、修复方案与改动文件、验证结果、预防措施及关联 Commit，并**严格脱敏**（不记录内网私有地址、真实员工隐私或未脱敏业务数据）。
   - 该文档随本次改动一并提交推送至 `https://github.com/bankshotbandwidth/AI-training`；同时因 `docs/` 不在 SkillHub 打包白名单内，不会打入 `dist/byd-poster-maker.zip`，不影响上传包体积。
5. **其他文档同步**：
   - 当架构路由、测试套件数量、部署步骤或关键护栏发生变化时，同步更新 `docs/HANDOFF.md`（及必要时的 `docs/DEPLOYMENT_GUIDE.md`），确保下一次新开会话能无缝衔接。
