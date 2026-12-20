# 项目交接文档（Handoff Guide）— `byd-poster-maker` 企业级海报制作 Skill

## 当前接手点 · v4.0.0-rc.3

先读 [换图测试与效果](ART_LIBRARY.md)、[操作约定](../references/art.md)和 ISS-059。发布记录及回退见 [CHANGELOG](../CHANGELOG.md)。候选包沿用安装名。未完成的旧任务继续用原安装，换版本可能被候选一致性检查拦截。素材改动同步核对 pairings、五种画幅、标识与预览顺序。运行 test_art_library、test_package_security 及 AGENTS.md 中的全部回归和打包流程。企业环境还需实测本机审图、附件和可点击的交付路径。

## 前序开发 · 场景成品候选

先看[员工自然语言回归](EMPLOYEE_1017.md)和 ISS-058。主线新增讲师照片核对、单人讲堂、带事实表分页、发布链接及改稿提示。使用当前 studio 命令和只读原话约定。旧稿优先在原引擎收尾。实测为本地 DeerFlow 主代理加真实 1017 与外部审图，投产前仍需内网验收。

从 [设计与实测](SCENE_DESIGN.md) 开始。安装入口保留 v3 名称，根 SKILL.md 仅引导成品和动态主视觉。新宿主走 studio 的 render、patch、publish、pages。旧版 poster_layout、自由画布和测试宿主保留作兼容回归，旧会话应使用原引擎收尾。主线集成为开发提交，历史稳定版本和标签不变。

## 历史接手点 · 第九轮受控排版

主线已统一为 `main`。当前候选 `v4.0.0-rc.2`，安装内容与 `9c10955` 一致。历史标签、附件摘要和回退范围见[版本记录](../CHANGELOG.md)。按[发布规范](../AGENTS.md#7-版本管理与每次发布必做项)执行，忽略旧记录中的分支推送指令。

先读[第九轮记录](V4_DS_ROUND9.md)、[部署说明](DEPLOYMENT_GUIDE.md)和 ISS-055、ISS-056。基线为 V4 的 05c5dad。历史 8B 的 1017 结果、8C 的离线回放见[第八轮](V4_DS_ROUND8.md)。历史结果不能代表本轮。保留失败样本和版本摘要。

常规单稿复用 scripts/poster_layout.py。独立入口使用冻结事实和业务简报，研发宿主在 prepare_assets 后开放 submit_layout，二者共用 compose。模板编号表示风格选择，05、07 仅在容量匹配时填范本。特殊构图才走自由画布。受控稿超容量须退回确认。所有通道按 delivery.json 的 exports 发布。生产接入还需核对工具授权、素材隔离、人工复核和外部登记。

每次打包先执行[仓库打包规范](../AGENTS.md#6-skillhub-每次打包前必须通过安全校验)。用 `python -B tests/test_v4_package.py --candidate` 更新唯一 dist 候选。仅预检用 `--check-only`，不带参数生成测试包。历史发行包按标签从 GitHub Release 取得。保留 v3 安装名，使用独立工作区试用。

## 第六轮 DeerFlow 主图和自由画布

先读[第六轮报告](V4_DS_ROUND6.md)与 ISS-040 至 ISS-044。使用本地 DeerFlow 主 Agent 与真实百炼 1017 运行 28 次，交付 27/28（96.4%）。末版五题复测后完整跑十题。十题交付 10/10（100.0%），独立复核 10/10（100.0%），看图后保留 9/10（90.0%），登记平均 17.9 秒，含最终答复平均 19.0 秒。保留轻量入口，DeerFlow 为可选研发依赖。对照页、测试包和逐次数据位于 workspace/round6，未发布。关注群码用途、重复图签、额外工具查询、色板适用范围和跨主题构图差异。

## 第五轮主视觉与模型调用

先读[第五轮报告](V4_DS_ROUND5.md)与 ISS-036 至 ISS-039。40 次真实 1017 请求，登记 39/40（97.5%）。末版四题复测和十题使用同一版本。最终十题登记 10/10（100.0%），独立通过 10/10（100.0%），看图后保留 9/10（90.0%），登记平均 21.8 秒。对照页、测试包和逐次数据位于 workspace/round5，未发布。下一步检查局部写死颜色、主视觉与主题的相关性、多图稿内部留白和修订请求失败。素材缩略图合并发送及工具菜单需生产宿主另接。

## 第四轮取色与主视觉

先读[第四轮报告](V4_DS_ROUND4.md)与 ISS-030 至 ISS-035。本轮 39 次 1017 真实任务，38 次登记，独立自动复核通过 36 次，另有两张视觉退回。完整十题 10 张登记、9 张通过独立自动复核，均值 22.3 秒。后续针对职业、裁切、颜色覆盖与地点做了专项复测，末版尚未重跑完整十题。桌面集成需接入素材采样、样式及图表同步。下一轮重点关注自由画布自定义色与取色混用、照片叠字实测对比度、重复短标和长尾耗时。测试包和逐次对照在 workspace/round4，未发布。

## 历史接手点 · 第三轮实测

先读[第三轮报告](V4_DS_ROUND3.md)与 ISS-025 至 ISS-029。52 次真实任务中 51 次本地登记、47 次独立自动复核通过，另退回一张遮挡稿。最终十题和同版重复共 14 次，部分占比与图片遮挡的后续专项复测单列，未用复测结果替换原始记录。最终工作区尚未完整重跑同一版本全套真实题。下一轮优先解决短标签重复、低密度画面留白和长文尾行，同时复核多图叠放与渲染用时。保留 v3 发行包，第三轮测试包在本地 workspace/round3。

## 历史接手点 · 第二轮模型实测

先读[第二轮记录](V4_DS_ROUND2.md)和 ISS-022 至 ISS-024。研发宿主已调整到默认 45 轮，允许显式指定 65。每个请求保留三稿、两次成品读图限制。末批六场景均登记并通过可自动核验的项目，平均 20.3 秒。第一轮 15 轮设置只用于历史对照。下一步关注急招等非结构化修饰语、暗底与空白、标题断行和重复短标，补充不同样本与同版重复运行。组合提交与计时需要内网宿主配合。尚未在实际内部 65 轮环境验收，保留 v3 发布包。

## 历史接手点 · 第一轮模型实测

先读 [首轮逐次记录](V4_DS_ROUND1.md) 和 ISS-018 至 ISS-021。已完成通道 A 六场景实测、修复和同题回归。最近各题汇总 5 张登记，招聘仍有轮次耗尽，双图小字和活动对比度待改进。下一步优先解决交付收尾并多次验证。保持 15 轮、三稿、两次成品读图的本轮条件用于对照。未通过真实内网验收，保留 v3 发布包。

## 历史接手点 · V4 离线候选

请先读 [T00–T10 离线验收](V4_OFFLINE_VALIDATION.md)。本轮没有发起模型请求。当前离线宿主仅覆盖通道 A，通道 B 通过真实 CLI 验证。下一阶段按用户安排再开始 DS 多轮对照、审阅轨迹和成品、定位修复、同题复测。当前保留 v3 正式包。以下为之前的开发记录。

## V4 接手点 · 2026-12-17

开发分支为 `V4`（大写），起点为 `exp/v3-procedural@f940741`。保留 v3 发行包。当前源码已包含通道 B 议程保护、通道 A 来源核对和 T02 图表校验。先在浏览器打开 [架构与视觉诊断](V3_ARCHITECTURE_VISUAL_REVIEW.html)，再看 [实施方案](V4_IMPLEMENTATION_PLAN.md) 第 04、07、08 节。方案中的时间目标和开发任务尚待逐项验收。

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

### T01 第一批 · 通道 B 议程核对

2026-12-17 在 macOS、Python 3.12、本机 Chrome 上复现。使用 `references/brief-example.json` 的 `archetype_example`，追加 11:00 合影留念，执行 `multi_variant.py --hero-rows 2`，默认 2 倍导出。独立检查在同张可见卡片内核对时间、标题与说明，不依赖新版检查标记。

| 本地单次运行 | 报告 all_pass | 候选渲染 | 每版正确配对数 | 首个可选合格稿 | CLI 墙钟 |
|---|---|---|---|---|---|
| 359931d | true | 6 | 0、0、0、0、0、0 | 无 | 13.130 秒 |
| T01 第一批 | true | 6 | 4、4、4、4、4、4 | 第 1 张，2.036 秒 | 13.105 秒 |

旧版没有首稿计时，首张 HTML 到 PNG 的文件修改时间差约 2.01 秒。新版六张均无错误或警告。上述时间截至本地生成选版图，未包含用户选择、成品登记或 API 请求，不能据此判断速度提升。本次云端只做 1017 版本探测。上文 C03 是历史样本。

- 在仓库根目录运行 `python tests/test_v4_agenda.py -v`。用 `python tests/test_v4_agenda.py --audit <目录>` 可独立复查同一四条输入的六张候选 HTML。保留旧版目录进行对照时，旧版命令退出码应为 1。
- 只向用户列出 `variants`。按 `index` 找到选中稿的 `brief_path`，用它初始化 `patch_poster.py`。检查 `report.pass`，未通过时保留原状态，不发布草稿。`rejected` 仅供诊断，`count_met` 单独表示数量是否满足。独立解压测试通过六选一、2 倍成品 2160 × 3840 和时间改稿。
- 当前核对的是 brief 内的议程字段。已覆盖 D01 交换时间、D02 同时段交换地点、D03 无数字及越界输入。字段校验以输入次序为准，无法识别上游已写错的 brief。超出四条请分流到通道 A 或 compose。

### T01 第二批 · 通道 A 来源核对

2026-12-17 在本地用错误样稿复现了两种误判。旧评测器放行了交换前两场时间的 C03 和只在 HTML 注释写照片文件名的 C07。新评测器分别报告两组 `FACT_GROUP_MISMATCH` 和 `REQUIRED_ASSET_NOT_VISIBLE`。1017 宿主离线回放还验证了错误首稿不能登记、修复稿才能交付，以及抠图后可独立复核。没有调用云端模型。

- 开发机运行 `python tests/test_v4_canvas_facts.py`。本轮覆盖 13 项测试，包括不依赖成品的来源快照、同一时间的不同地点、明确共享时间、单位与负号、隐藏和错图、改稿与失败保护。独立评分从原测试输入和人工分组重建核对依据，不信任候选的事实报告。
- 内网接入参见 [部署指南](DEPLOYMENT_GUIDE.md)。运行时新增 `scripts/canvas_facts.py`，与渲染器一同分发。宿主在调用模型之前提取支持的源字段，会话内的 `facts_vN.json` 仅供复核，不能加入发行包或遥测。短文自动提取可能漏掉自由表述，长文和关键任务应使用确认清单。
- `facts.status=passed` 只代表声明项通过。未提供可靠来源时记录 `uncovered`。无法据此判断所有自由文案有无虚构、所有遮挡和二维码扫码质量。仍需真实宿主与授权的 1017 样例检验误报率。

### T02 · 图表准确性

2026-12-17 使用同一组合成数据对照原版与开发版。默认逻辑宽度为 920。

| 样例 | 原版 | 当前结果 |
|---|---|---|
| 五项 KPI | 返回 5 项，仅画出 4 项 | 分两行展示，依次核对 5 个 ID、标签和数值 |
| 横条 0%、0.01%、99.99% | 前两项有最小宽度，末项显示 100% | 零值无前景，后两项宽度为 0.0888 和 887.9112，文本保留原精度 |
| KPI 和雷达零值 | 至少画 2% 进度和 8% 半径 | 不画进度弧，雷达顶点回到圆心 |
| 环图 30 和 20 | 统一铺满整圆 | 占比用百分制横条，计数按 60% 和 40% 画环 |
| 缺值、负增长、超额 | 缺值按零处理，进度被截断 | 缺值返回字段位置，负增长和超额使用共用零轴的横条 |

- 运行 `python tests/test_v4_charts.py`。13 项离线测试覆盖 D04–D06 和 D07 的图表部分，直接检查 SVG 图元、同页引用、换色、CLI 及离线宿主反馈。长中文 KPI 在本机 Chrome 测得行框高 36 像素，换行间距调整为 40 像素后未检出文字相交或越界。
- 调用方式见 [部署指南](DEPLOYMENT_GUIDE.md)。图表内的源数据用于换色与追溯。已嵌入海报的 SVG 仍可能受外层裁剪、缩放、遮挡及字体替换影响，本轮未做通用页面级验收。

### T01、T02 · 真实 1017 自由画布回归

2026-12-17 在 macOS 研发机通过阿里云百炼调用 `deepseek-v4.1-flash-1017`，使用四条虚构任务，自动确认推荐，真实工具、成品读图回传、浏览器渲染和本机登记。共 5 批四场景、3 批定向复测，25 次任务、320 轮已核验响应。另做一次六轮参数诊断，未混入任务数。运行与复查命令见 [1017 测试说明](DEEPSEEK_1017_TESTING.md)。

首轮只有四项议程完成交付。之后一批曾全部登记，复查却发现深色底上的 KPI 文字最低对比度约 1.03∶1、月报最低约 2.23∶1。增加配套底色和低对比度前景回退后，最后一次四场景回归通过两项。修复独立序号误判及百分比精度后重测其余两项，随后对因 flex 收缩至 8.15 像素的月报单独修复复验。各任务最近一次结果如下，跨批次汇总不能视作一次完整通过。

| 任务 | 耗时 | 模型轮次 | 渲染 | 复核 |
|---|---:|---:|---:|---|
| A01 四项议程 | 43.431 秒 | 14 | 2 | 8 项均通过，含标题、地点和四组时间议题 |
| D02 同时段两场 | 21.467 秒 | 11 | 1 | 两场不同日期与地点正确 |
| D04 五项 KPI | 27.964 秒 | 9 | 1 | 五项及弧长正确，项目文字最低对比度约 16.97∶1 |
| D06 部分份额和人数 | 20.927 秒 | 9 | 1 | 两个条宽与两个扇区正确，项目文字至少 23.42 像素，最低对比度约 4.55∶1 |

运行时修复与测试宿主的改动需分开部署。宿主自动注入字体、色板和图表的协议见部署指南。通道 B 只做了离线验证。当前成品仍有大段内部留白和部分信息区偏小的问题。下一次应冻结版本跑重复批次，独立核对可见内容和视觉效果，保留失败样本。部分任务与离线测试同时运行，耗时不作为性能基准。

### 后续工作

本节原计划的 T03、T00 研发宿主计时和 T10 交付定位已接入离线候选。当前状态见文首。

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
8. **成品示例仅本地保留**。根目录 `examples/` 已忽略，不随仓库推送。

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
| `examples/` | 本机生成的成品预览，Git 忽略 |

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
