# AGENTS.md — 海报制作 Skill V4 开发与桌面智能体体验优化指南

> 当前 main 开发候选见[场景设计与实测](docs/SCENE_DESIGN.md)。单一 Skill 入口，按成品模板 ready 或动态主视觉 dynamic 制作。设计取舍和看图返工规则在 references/classics.md，内招六款等输入规则在 references/office.md。先核原文和附件，再用 scripts/studio.py 暂存、看图、发布、改稿。不要自动退回自由画布。第九轮及更早的 CLI 保留给既有集成和回归。沿用 v3 安装名，dist 只保留最新 V4 候选包，候选测试包另存 workspace/v4，推送时使用 dist/byd-poster-maker-v4-candidate.zip。每个用户明确要求的六选一任务限一个隔离预览批次，记录实际尝试数与成本。每次请求均最多三次成稿渲染、两次成品读图。只登记与本轮完成回执 exports 一致的文件。生产验收前不得宣称正式发布。

> **版本规则**　唯一长期开发与发布主线为 `main`。每次对外发布必须有附注 Tag、[版本说明](CHANGELOG.md)和对应 GitHub Release，详见第 7 节。旧的 `V4`、`exp/v2-canvas`、`exp/v3-procedural` 只作历史参考。旧文中的默认分支和推送命令以本节与第 7 节为准。
>
> 接手先读 `docs/HANDOFF.md`、`CHANGELOG.md` 和 `docs/V4_IMPLEMENTATION_PLAN.md` 的最新记录。按实测范围报告，未经验证不要标记 T01–T10 已完成。
>
> 员工自然语言全流程回归见 [测试说明](docs/EMPLOYEE_1017.md)。使用 tests/run_employee_1017.py 逐案跑，tests/audit_employee.py 事后核对。审图意见、原始会话、候选和发布文件只留 workspace。
>
> 新入口真实选款和字段测试按 tests/test_scene_1017.py --live 运行指定合成题，沿用 tests/run_deepseek_1017.py 的版本探测和响应校验。将候选逐张看图，发现问题按原文改动并重排，区分模型、离线回放和目视结果，不将本地通过当作内网验收。
>
> 海报模型回归默认用 `tests/run_deepseek_1017.py` 直连阿里云 1017。缺失凭据或版本不匹配时停止该实测，禁止使用其他模型冒充。离线回放与模型实测分开记录。测试端点仅从环境或被忽略的本机配置读取。禁提交密钥、用户专属地址、工作区、虚拟环境和原始会话。

---

## 1. 项目定位与当前阶段目标

- **归属部门**：比亚迪大数据中台管理部门
- **项目名称**　企业海报制作 Skill V4，安装名 `byd-poster-maker-v3`
- **服务对象**：全集团各事业部及子品牌（王朝、海洋、腾势、方程豹、仰望、弗迪、研究院、职能部门等）的通用中台能力
- **目标宿主**：公司内部桌面智能体（参考/基于 **DeerFlow** 架构，运行于 Linux/Docker 容器或桌面沙箱，具备多轮会话工作区、工具调用与前端 Markdown 渲染能力；主力轻量模型如 `DeepSeek-V2.5-Flash`，生图支持 `text2img-drawer`）
- **GitHub 仓库**　`https://github.com/bankshotbandwidth/AI-training`，默认分支 `main`。
- **当前目标**　优先保证受控排版、事实核对、具名交付和离线兼容性。以下旧版自由画布等能力说明供维护和回归参考。

---

## 2. 核心架构与目录速查

v2 双通道执行链路：
- **通道 A（默认主力 · 自由画布通道）**：`canvas_tools.py` 离线原子工具（底图列表与拼图拷贝 / WCAG 自动取色 / 本地 WOFF2 字体 / 离线 SVG 二维码 / Opt-In 品牌 VI / `clean-image` 一键去水印）→ 大模型遵循 `SKILL.md` 排版底线编写自包含 HTML/CSS（`draft_vN.html`）→ `render_and_inspect.py` 离屏 `@2x` 渲染（可选 `--jpg` 群发压缩版）+ 强 DOM/寡字/小字/防重硬检 → **`read_image` 多模态视觉终检（不阻塞导出）** → 多轮基于 `draft_vN.html` 局部精修并统一输出至 `poster_final.png`。
- **通道 B（可选快车道 · Fast Path）**：常规 `9:16` 竖版、条目 ≤ 4 条、无讲师/奖品附图且需 `2×3` 多方案选版时，可复用 `multi_variant.py` + `patch_poster.py`；超出固定原型后直接读 `poster.html` 平滑转入通道 A 精修。

| 路径 | 职责说明 |
| :--- | :--- |
| `SKILL.md` | **核心 Agent Skill 指令**（内网发行版，体积严格 `< 7500 bytes`，直接面向桌面智能体执行） |
| `scripts/canvas_tools.py` | **核心原子工具箱**：`list-heroes --copy-sheet`、`palette`、`mood-palette`、`list-recipes`、`font-css`、`qrcode`、`brand`、`portrait-cutout`、`clean-image`、`chart`、`gen-hero` |
| `scripts/procedural_graphics.py` | **v3 纯 Python 离线程序化视觉引擎**：精确矢量 SVG 数据图表（`donut`/`bar`/`kpi`/`radar`）+ 毫秒级影棚程序化底图（`aurora_silk`/`glass_prism`/`ink_wash`/`topo_grid`/`festive_bokeh`，WCAG 亮度校准 + 无暗边模糊 + 微噪点纸纹） |
| `scripts/render_and_inspect.py` | 离屏 `@2x` 渲染（内置 Linux 容器安全启动参数、`--jpg` 群发导出、超时结构化报错与强清理）+ 强 DOM 裁判（含 `IMAGE_DISTORTED`、`data-allow-dup` 豁免、`FONT_TOO_SMALL`、`CANVAS_AUTO_EXPANDED`、`pngWidth/Height`） |
| `scripts/color_extractor.py` | `<30ms` 离线底图自动取色（WCAG AA + 黄绿发脏色相校正 + `badge_accent`）+ 安全留白区检测 |
| `scripts/brand_vi.py` | 7 大子品牌 Opt-In 标准色板与深浅双底色 URL 编码矢量 SVG Logo |
| `scripts/font_loader.py` | 8 套本地免费商用 WOFF2/TTF 字体自动加载器（已移除优设标题黑，保留得意黑，`--font-impact` 兼容回退思源黑体） |
| `scripts/make_qrcode.py` | 零三方依赖纯 Python 离线矢量 SVG 二维码生成器 |
| `scripts/layout_archetypes.py` / `multi_variant.py` / `compose_blocks.py` / `patch_poster.py` | 通道 B 快车道原型、2×3 选版矩阵与增量 Patch 引擎（兼容复用） |
| `references/` | 文案规则、画幅与乐高规范、AI 视窗规范与标准 JSON 示范 |
| `assets/curated_heroes/` | 120 张（8 场景 × 15 风格）离线无字底图 + `manifest.json` + 8 张 15 图速览墙（`heroes_sheet.jpg`） |
| `assets/fonts/` & `assets/brands/` | 8 套 WOFF2/TTF 商用免费字体；7 大品牌 14 份双底色矢量 SVG |
| `docs/ISSUE_FIX_LOG.md` | 问题追踪与复盘日志（按 `ISS-001` 递增记录现象、根因、修复方案、验证与预防措施） |
| `docs/HANDOFF.md` & `docs/DEPLOYMENT_GUIDE.md` | 基线交接、内网部署集成与排障清单 |
| `tests/test_v3_procedural.py` & `tests/test_v2_canvas_tools.py` | v3 离线程序化图表/底图测试、v2 原子工具与自由画布 E2E 回归测试 |
| `dist/byd-poster-maker-v4-candidate.zip` | 面向内部 SkillHub 的白名单精简分发包（`< 100 MB`） |

---

## 3. 内部桌面智能体（DeerFlow 架构）体验优化准则

在修改 `SKILL.md`、`references/` 或 `scripts/` 时，优先从真实内部员工在桌面智能体里的使用体验出发：

1. **指令防幻觉与自由画布底线约束**：
   - v2 鼓励大模型在自由画布上排布高质量自包含 HTML/CSS，但必须通过 **`SKILL.md` 排版底线 + DOM 强裁判** 兜住轻量模型（如 Flash）的视觉下限：默认统一用修长 `9:16`（`1080×1920`），仅极简信息（≤3 项）自动切 `3:4` 防空洞；1080px 画布标签 ≥ 24px / 正文 ≥ 32px / 主标题 ≥ 76px；`--font-display` 仅用于主标题，日期正文必用 `--font-sans` 并加字距；严禁“顶部硬切小图 + 底部大白板”。
   - `SKILL.md` 必须精简清晰，体积严格控制在 **`< 7500 bytes`**，避免挤占宿主上下文预算；新增或调整脚本参数时必须同步更新 `SKILL.md`。
2. **工具绑定与优雅降级**：
   - 本仓库（内网发行版）固定绑定内部工具名：**`read_image`**（多模态视觉终检与查看底图速览墙）与 **`text2img-drawer`**（可选文生图增强，带水印素材一步用 `canvas_tools.py clean-image` 清理）。
   - **严禁**引入占位符（如 `{{TOOL_...}}`）或本机私有开发工具/MCP 名称（如 `seedream-5-5`、`read_file`）。
   - 当上述视觉工具未启用、报错或重试满 2 次时，流程必须无缝降级：底图回退 120 图离线池，质检以 DOM 硬检为准立即放行交付 PNG，严禁阻塞导出；**未真实调用 `read_image` 时严禁声称已做视觉检查**。
3. **跨平台与沙箱兼容（Windows 开发 ↔ Linux/Docker 容器运行）**：
   - `render_and_inspect.py` 必须默认携带容器安全启动参数（`--no-sandbox`、`--disable-dev-shm-usage`、`--disable-gpu`、`--font-render-hinting=none`），支持 `PLAYWRIGHT_CHROMIUM_PATH` 探测，并用 `try/except/finally` 保证超时返回结构化 JSON 且彻底回收浏览器进程。
   - 沙箱环境下不得假设看图工具可直接读取 Skill 安装目录；选图速览墙通过 `list-heroes --copy-sheet "<SESSION_DIR>"` 拷贝到当前工作区后再读取。
4. **交互闭环与多轮体验**：
   - 保护 5 个关键体验门禁：**极模糊输入一次性追问**、**首次出图必展「0 秒选型双墙」**（无论原本齐全还是追问补齐，必先展示 `recipes_sheet.jpg` 与 `palettes_sheet.jpg` 让用户选或确认按推荐生成；仅当用户已上传明确参考海报或自带底图并要求直接仿作/排版时，可免展双墙直出）、**事实零虚构与表达善提炼**、**`read_image` 真实视觉终检（不阻塞）**、**多轮精修不改终稿路径**（草稿用 `draft_vN.html`，终稿统一输出 `poster_final.png` 及 `poster_final_share.jpg`，避免更换文件名与宿主产物登记机制冲突）。
   - 交付说明必须对照渲染返回的真实 `pngWidth × pngHeight` 汇报画幅，杜绝误报。
5. **响应速度意识**：
   - 保持离线取色 `<30ms`、`clean-image` `<150ms`、多轮局部改 HTML 重渲 `<5s`；避免在常规路径引入冗余调用或重复生图。

---

## 4. 不可违背的业务与技术红线（Hard Rules）

1. **全集团去部门化**：严禁在默认模板、范本或生成逻辑中硬编码任何部门名或默认「BYD」抬头；机构/品牌署名必须严格来自用户输入，未提及则留空不显示。
2. **事实零虚构，表达善提炼**：时间、地点、讲师、主办方、大纲、奖品、参与要求等事实必须严格源自用户输入，严禁无中生有编造大纲板块或规则来凑字数；长文本/文档须主动提炼浓缩为短句与要点卡片（切忌大段照搬），精简输入可克制润色引导并用 `3:4` 紧凑构图兜底。
3. **二维码默认关闭**：仅当用户提供真实链接或上传二维码图片时渲染，绝不虚构假二维码或联系方式。
4. **品牌 VI 纯增量（Opt-In）**：7 大品牌官方色板与矢量 SVG Logo 默认关闭，优先使用 `color_extractor.py` 离线取色；仅在用户明确要求时开启。
5. **100% 纯内网离线**：生成的所有 HTML、文档与资源严禁包含任何 `http/https` 外链（CDN、Google Fonts、外链图片等）；`render_and_inspect.py` 外网拦截必须保持生效（精准放行 inline SVG 命名空间）。
6. **默认必配无字底图**：淘汰无配图纯白板硬排版，默认从 120 张离线无字底图池匹配（或 `text2img-drawer` 生成无文字底图），底图与内容区须自然融合。
7. **审美基调约束**：坚持明亮、通透、现代杂志编辑感、阳光建筑、陶瓷/玻璃静物、扁平插画、温润丝绸、新中式水墨风格；避免暗黑赛博风、顶部硬切小图配大片死白。
8. **字体路由逻辑冻结**：除非用户显式要求，**不要修改** `font_loader.py` 与底层字体自动选择路由规则，也不要给 `patch_poster.py` 增加 `--font` 参数。
9. **SkillHub 静态安全扫描红线**：所有运行时 `.py` 脚本严禁出现 `base64.b64encode`、`open(path)` 和 `open(*_path)` 命名（如 `open(img_path)` / `open(png_path)`）与裸 `^ 0x5412`；`SKILL.md` frontmatter 必须包含 `license: Proprietary`。
10. **安全与隐私红线**：严禁将任何 API Key、Token、内网私有地址、员工域账号、未脱敏真实业务数据或员工隐私信息写入代码、文档或提交至 GitHub。

---

## 5. 开发与修改后验证规范

修改 `scripts/`、`SKILL.md`、`references/` 或 `assets/` 后，提交前必须在本地运行核心测试套件（Windows PowerShell）：

```powershell
# v2 核心原子工具、自由画布与跨平台护栏（必跑）
python tests/test_v2_canvas_tools.py
python tests/test_cross_platform_and_guardrails.py
python tests/test_step2_archetypes_and_variants.py
python tests/test_patch_multi_engine.py
python tests/run_e2e_suite.py

# 成品模式、原图绑定和模拟换图
python tests/test_studio.py
python tests/test_art_library.py
python tests/test_office.py
python tests/test_dynamic.py

# 按改动范围补充回归
python tests/test_brand_vi_optin.py
python tests/test_user_media_and_qr.py
python tests/test_fonts_verified.py
```

- **核查 `SKILL.md` 规范**：确认体积 `< 7500 bytes`，含 `license: Proprietary`，无 `{{TOOL_`、无 `seedream-5-5`/`read_file`，内网工具名为 `read_image` 与 `text2img-drawer`。
- **本地示例目录**：仓库根目录的 `examples/` 仅在本机保留，禁止强制添加、提交或推送。每次推送前执行 `git ls-files -- examples/`，输出应为空。

---

## 6. SkillHub 每次打包前必须通过安全校验

**测试包、候选包、重打包一律执行。** 从仓库根目录运行下列入口。禁止手工压缩、直接复制旧测试包至 dist、使用优化模式跳过断言或通过改名掩盖不受控的文件读取。每次构建自动重做预检，之前通过的记录不能替代本次检查。

| 用途 | 命令 |
|---|---|
| 仅检查待入包文件，不写 ZIP | `python -B tests/test_v4_package.py --check-only` |
| 完整检查并生成 workspace/v4 测试包 | `python -B tests/test_v4_package.py` |
| 完整检查并更新 dist/byd-poster-maker-v4-candidate.zip | `python -B tests/test_v4_package.py --candidate` |
| 修改打包规则后执行安全回归 | `python -B tests/test_package_security.py` |

涉及 SKILL.md、references、scripts 或 assets 的运行时变动，推送前必须用 `--candidate` 生成并提交对应候选包。仅改测试或文档时可保留已验证的同内容包。dist 只保留最新的一个 ZIP，测试包放在 workspace/v4，旧版从 Git 历史获取。安装目录沿用 `byd-poster-maker-v3/`。

1. **打开输出 ZIP 之前**，由 `tests/package_security.py` 核对白名单、全部源文件和入口。白名单独立存放在 `tests/v4_package_files.txt`，每行一个仓库相对路径，校验已评审的文件名集合摘要。打包不依赖任何已有 ZIP。增删成员时先逐条审查差异，再同步第 6 节和 `NAMES_SHA256`。缺文件、越界路径、符号链接、硬链接或集合异常必须停止。
   - 全部运行时 Python 脚本检查 `open(path)`、`open(*_path)`（含 Pillow 调用、空白和额外参数）、`base64.b64encode` 与裸 `^ 0x5412`。涉及读取时核实来源，限制在获准目录，校验文件身份、类型及图片编码，按只读流解码。禁止读取凭据和敏感系统文件。
   - Python、Markdown、JSON、HTML、CSS、SVG 统一扫描密钥和私钥特征、私有配置、用户目录、敏感路径及外链资源引用。SKILL.md 必须小于 7500 字节，头部含 `license: Proprietary`。二进制字体和图片按白名单与字节一致性检查。敏感信息还需人工复核，不能把本地检查等同于内部平台验收。
2. **失败即停止**。命中时按文件、行号和规则定位，禁止回显匹配到的凭据。不得发布、提交或推送失败的包。修复后从头重跑。收到新的 SkillHub 告警时必须先复现，补充检查器和回归样例，同步本节与问题日志。
3. **白名单（仅保留运行时必需文件）**：
   - `SKILL.md`
   - 新增运行依赖 `scripts/studio.py`、`art_library.py`、`scene_catalog.py`、`classic.py`、`editions.py`、`office.py`、`office_layout.py`、`office_pages.py`、`recruiting.py`、`wan_asset.py`、`prize_art.py`。
   - 仅按逐文件清单纳入 `assets/classic/`、`assets/editions/`、`assets/print.css`、`assets/plates/`、`assets/preview/collection.jpg`，以及 references 中的 classics、fields、office、wan、art。新 CSS 禁外部或动态资源，旧版带内联纹理的 poster-craft.css 锁定已审查内容摘要。逐张验证 PNG、JPEG 编码及尺寸。新增 assets/curated_heroes/pairings.json、assets/classic/replacement.css 和 19 张静态 SVG。逐图核对 SVG 标签、属性和本地渐变引用。当前清单 352 项。干净解压还需运行 studio 内招双图、改号、检索换图、旧稿完整性及重复发布检查。
   - `references/`（全部参考规范与 `brief-example.json`）
   - `scripts/` 中的运行时脚本：`canvas_tools.py`、`poster_layout.py`、`procedural_graphics.py`、`render_and_inspect.py`、`canvas_facts.py`、`color_extractor.py`、`brand_vi.py`、`font_loader.py`、`make_qrcode.py`、`layout_archetypes.py`、`multi_variant.py`、`compose_blocks.py`、`patch_poster.py`、`render_template.py`
   - `assets/fonts/`、`assets/brands/`、`assets/css/`、`assets/pickers/`（`recipes_sheet.jpg` 与 `palettes_sheet.jpg`）
   - `assets/curated_heroes/manifest.json` 及 `assets/curated_heroes/01_*` ~ `08_*`（120 张离线底图 + 8 张 `heroes_sheet.jpg`）
4. **必须剔除的非运行文件**：
   - `examples/`、`template_library/`、`docs/`、`tests/`、`dist/`、`README.md`、`AGENTS.md`、`.git/`、`.gitignore`
   - 运行时临时目录：`workspace/`、`output/`、`outputs/`、`templates/`、`assets/ai_heroes/`、`assets/qrcodes/`
   - 底图质检墙与草稿：`assets/curated_heroes/00_curated_heroes_*_wall.*`、`assets/curated_heroes/remaining_27_prompts.json`
   - 维护脚本与缓存：`scripts/rebuild_*.py`、`scripts/finalize_library.py`、`scripts/inline_templates.py`、`scripts/render_library.py`、`scripts/build_hero_sheets.py`，以及所有 `__pycache__/`、`*.pyc`、`.DS_Store`、`Thumbs.db`
5. **压缩和复检**。只压缩预检通过的字节快照。先写同目录临时 ZIP，严格小于 100,000,000 字节。重新打开，核对成员名称、数量、CRC、逐文件内容和静态规则，再干净解压测试出图、选版、改稿、登记与失败保护。通过后复核 ZIP 摘要，原子替换目标。失败保留原包。记录文件名、字节数、成员数、SHA-256 和测试结果。

---

## 7. 版本管理与每次发布必做项

### 7.1 主线和版本号

- 在 `main` 集成和发布。可以用短期主题分支或 PR，完成后合入主线。不要再按大版本维护长期开发分支。保留历史分支，删除需单独授权。
- 使用 SemVer。附注标签为 `v主版本.次版本.修订号`，不兼容变更升主版本、兼容新功能升次版本、兼容修复升修订号。预发布用 `vX.Y.Z-rc.N`，从 1 递增。研发轮次、试验分组、安装名不决定版本号。普通提交无需发版。
- 迁移时历史标签按 CHANGELOG 指定的清理后快照补录。今后标签只指向已经验证的 main 发布提交。尚未完成生产验收的候选只能发 Pre-release，不标为正式版或 Latest。通过验收后另发正式标签及 Release，保留原候选。
- 本地和远端先查重，包括同名草稿。禁止移动、重用、删除已发布标签、覆盖旧附件或强推主线。仅说明笔误可原地补充勘误并记录日期。源文件或安装包变化必须升版。

### 7.2 发布前

1. 核实远端仓库、默认分支、主线最新提交和权限。所有远端 Git 命令显式清空代理。先执行以下命令，远端有新提交须先合并、复核、重测。

   ```sh
   git status --short --branch
   git -c http.proxy= -c https.proxy= fetch origin --tags
   git -c http.proxy= -c https.proxy= ls-remote --symref origin HEAD 'refs/heads/main' 'refs/tags/*'
   git tag --list
   git ls-files -- examples/
   ```

2. 按第 5、6 节回归、安检、打包及干净解压测试。任何失败都停止发布。运行时变更须重建候选；仅文档变更复用原包时，也须核对本次白名单、原包逐项内容及摘要。dist 仅留一个最新版 ZIP。历史附件从对应 Release 取回，不在 dist 堆积。
3. 更新 CHANGELOG 的版本索引与独立章节、README 下载入口及 docs/HANDOFF.md。写明变化、修复、版本来源、适用范围、升级兼容、已知限制、回退目标、实测与离线证据、安装目录、附件名称、体积、文件数、SHA-256。每次修复同步 docs/ISSUE_FIX_LOG.md，按 ISS 编号记录发现与修复时间、分类、现象、根因、改动、验证、预防及关联提交。部署变化同步 docs/DEPLOYMENT_GUIDE.md。
4. 使用 Conventional Commits，如 `feat(layout): support grouped schedules`。逐路径 git add，禁止批量暂存全仓。审查 git diff --cached、git diff --cached --check 和提交树。不得包含根 examples、私人资料、密钥、内网地址、原始会话、临时工作区、虚拟环境。未跟踪的用户文件留在原处。

### 7.3 发布与核验

1. 确认本次已获发布授权、当前为 main、待发布 SHA 与已验提交一致、origin/main 是其祖先，且目标标签不存在。下面的 POSIX 示例需要将 TAG 设为实际版本，先核对 RELEASE_SHA。受保护分支先通过 PR 合并，切到合并后的 main 复验并在合并后的 SHA 上打标签。

   ```sh
   : "${TAG:?请先设置本次版本号}"
   RELEASE_SHA=$(git rev-parse HEAD)
   git merge-base --is-ancestor origin/main "$RELEASE_SHA" &&
     git tag -a "$TAG" "$RELEASE_SHA" -m "$TAG · 见 CHANGELOG.md 对应章节" &&
     git -c http.proxy= -c https.proxy= push --atomic origin refs/heads/main:refs/heads/main "refs/tags/$TAG:refs/tags/$TAG"
   ```

2. 只推送本次主线与指定标签。核对远端 main SHA 和附注标签解引用后的 SHA。用 GitHub CLI、API 或网页为该标签新建 Release 草稿，标题含版本和中文主题，正文采用同版 CHANGELOG 章节。上传该提交 dist 中已校验的原始 ZIP。GitHub 自动生成的 Source code 不是安装附件。候选标记 Pre-release，正式版通过验收后才设 Latest。
3. 核对草稿附件名称、大小及服务端 SHA-256；无摘要时下载复算。无误后发布并重新读取非草稿 Release，核对标签、状态、说明、下载地址和附件摘要。复核 main 与 Tag 提交树不含 examples，dist 唯一，工作区无意外变更。向用户报告提交、标签、Release 链接、校验结果和未验范围。
4. 推送成功但 Release 未完成时，保留既有标签。核对提交和摘要后，复用同一草稿补传缺失附件并重新核验，禁止重新打标签或覆盖同名资产。发现已发布内容错误时立即停止推广，记录问题、恢复上个已验证 Release 及对应宿主配置，保留会话与回执。需要撤回代码时在 main 上用 git revert 或修复提交，经全套检查后以新版本发布。
