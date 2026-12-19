# 用 DeepSeek 回归 V4 海报

## 第九轮 · 业务字段与排版路由

在同时具备海报依赖、DeerFlow 和已配置百炼端点的授权环境，从仓库根目录运行。第一个命令仅列计划，第二个离线执行主图，第三个会发起收费调用。仅允许已登记的合成题。密钥通过当前进程环境 POSTER_ALIYUN_API_KEY 提供，macOS 也可加 --dialog 隐藏输入，禁止写入仓库、终端日志或聊天记录。

```bash
python -B tests/run_layout_trials.py
python -B tests/test_deerflow_poster.py
python -B tests/run_layout_trials.py --run --cases V02 V03 V06 V08 V10 V12
```

复用 run_visual_pairs.py 当前版本 worker。先发最小探测，仅在模型回执核实后投递真实任务。输出在忽略的 workspace/round9 下，按 inputs.json 固定文件摘要。核对 telemetry 中每轮模型、来源、耗时、渲染数和本地回执，再目视成品。退出码不能单独证明每个任务交付成功。没有密钥、鉴权失败或版本不符须停止实调，不切换模型。测试历史见[第九轮](V4_DS_ROUND9.md)。

## 第八轮 · 同期交错测试

[第八轮记录](V4_DS_ROUND8.md)中的 8B 对应 cc64b10。需要复现当时的判定时在该提交的独立工作区运行。当前工作树会评测新版，使用新的目录存放结果。

基准取本分支第七轮末版 a38b097。先从仓库根目录准备干净的基准目录，已有目录会由启动器逐文件核验。仅使用已批准的合成题和附件。下列命令需使用装好 DeerFlow 和海报运行依赖的同一 Python 环境。第一次运行前先按本文配置本地百炼地址。密钥通过隐藏输入或当前进程环境传入，禁止记录终端输入、进程环境或上传原始会话。

```bash
mkdir -p workspace/round8/base
git archive a38b097 SKILL.md scripts assets references tests | tar -x -C workspace/round8/base
python -B tests/run_visual_pairs.py --repeats 1 --history
python -B tests/run_visual_pairs.py --repeats 1 --history --run
```

仅最后一条真实计费。macOS 可加 `--dialog`。一次包含 12 道构图题及 10 道历史题，每题两版共 44 次。两进程串行轮换，历史题也重新调用。重复次数只作用于 12 道构图题。原生入口、开发宿主和运行时一同参与比较。每轮先验版本，返回的每次模型调用也要核验。缺配置、版本不符或服务异常停止。模型耗尽轮次按失败留存。

复制启动器打印的本地批次目录名，下面以 `$run` 表示。复核只读成图和原始回执，不再调用模型。

```bash
python -B tests/inspect_visual_pairs.py "$run"
python -B tests/summarize_visual_pairs.py "$run"
```

`summary.json` 是运行器快速计时。`inspection.json` 含逐稿图像摘要比对、DOM、可见内容和 Token 复核结果，`visual-summary.json` 区分全部请求、双方都登记的配对及历史子集。保留失败样本。计时门槛通过不代表视觉或内容通过。原始测试目录禁止提交。第七轮使用第六轮本地快照，历史十图为跨批视觉参照，不能与第八轮累计为同一个分母。

## 第六轮可选 DeerFlow 入口

在已安装 deerflow-harness 2.3.0-dev、langchain-openai、PyYAML 及海报运行依赖的隔离 Python 3.12 环境运行。可复用 PPT 测试项目的 DeerFlow 评测环境。按下文配置百炼，密钥使用隐藏输入，禁止写入命令行和报告。仅测获准上传的合成题。保留原 tests/run_deepseek_1017.py 轻量入口。

```bash
python -B tests/test_deerflow_poster.py
python -B tests/run_deerflow.py --aliyun --max-turns 65 --thinking disabled --auto-confirm --case R34 --case C08 --case R33 --case C09 --case D04
python -B tests/run_deerflow.py --aliyun --max-turns 65 --thinking disabled --auto-confirm --case C08 --case R31 --case R33 --case D04 --case C09 --case C03 --case D06 --case C01 --case R32 --case R34
```

- 使用原生 make_lead_agent、技能发现、RBAC 和工具节点。模型先读唯一授权的 SKILL.md，工具只开放海报功能。每题新建线程、目录和授权配置。每进程串行执行，不要并发修改全局 DeerFlow 配置。配置在该题 .graph 目录。严禁将此目录、用户路径和原始输出提交到仓库。
- 原生图使用严格核验的同一 1017 客户端。默认 65 次非探针模型请求、480 秒，含最终答复，默认关闭思考以延续前五轮。PPT 的默认思考模式不同。主模型收到真实缩略图和成图。保留三次渲染、两次成图读图和三次素材预览预算。无内部生图服务时不提供该工具，离线图库和程序化作图仍可用。
- 主图外仍使用受限工具代理、双墙自动确认、事实冻结、阶段工具菜单和本地登记。未接入内部文件服务、消息队列、前端、生产鉴权或内部推理服务。正式部署参数以内部环境为准。
- telemetry.json 的 harness、deerflow_version、skill_listed、skill_read、bound_tools、assembly_ms 与 rounds 内的 acknowledged 用于证明真实链路。active_ms 包含装配、登记和最终回复，registration_start_ms 加 registration_ms 可核对自动确认条件下的登记时间。逐张数据见[第六轮报告](V4_DS_ROUND6.md)。

## 第五轮主视觉与耗时

[第五轮逐次报告](V4_DS_ROUND5.md)。在已经按下文配置 1017 的研发环境执行，先用 R33、C08、R31、D04 四题，再独立运行十题。确认选型由合成用例自动完成。保留每次独立目录，不覆盖失败或换用成功的同题稿。

```bash
python tests/run_deepseek_1017.py --aliyun --auto-confirm --max-turns 45 --case R33 --case C08 --case R31 --case D04
python tests/run_deepseek_1017.py --aliyun --auto-confirm --max-turns 45 --case C08 --case R31 --case R33 --case D04 --case C09 --case C03 --case D06 --case C01 --case R32 --case R34
```

准备素材时最多随工具结果送两张 384 像素以内的缩略图，消耗原素材预览预算。终稿读图单独限两次。按阶段提供工具，修订或看图预算耗尽且有已看合格候选时保留交付与报告阻塞，最多两次决策。记录 art_previews、final_decisions 与 DOM composition，另做独立验收。评分只汇总该批实际请求的题，未交付也进分母。人工看图单列。

## 第四轮取色与构图

见[第四轮报告](V4_DS_ROUND4.md)。复用下方十题。色彩变化较大的同题重复用 `--case R33 --case C08 --case C09 --case D04`，另测指定色 R34。对照时保留独立批次，禁止覆盖未登记和人工退回的结果。

- `prepare assets --mood <id> --sample <会话照片> ...` 可重复传照片。宿主根据绑定素材调用。查看 tones 中的 id、原色样、代表色、比例、亮度、细节重心及留白。默认只采样已备好的底图和指定照片，gen-hero 新图需另行取色。
- 让模型在 .poster-canvas 上选择 data-tone，或省略它写自定义色。核对 draft_state.json 的 selection.tone、实际入画文件和浏览器计算的 --accent、--bg、--ink。图表查原始数据与最终 SVG。telemetry 的轮次保存脱敏色样及选择编号，原始草稿只留本地。检查实际可见性、裁切、低透明度、扫码用途与姓名职务。命中提示不等于必须改稿。
- 本地离线专项用 `python tests/test_v4_art.py`。其余复核命令见下。测试宿主的自动采样、挂载样式和重算图表操作需由正式桌面宿主实现或按 SKILL.md 手工执行。

## 第三轮排版与泛化回归

见[第三轮报告](V4_DS_ROUND3.md)。同批十题可使用以下命令。重复采样时另起进程，用相同参数与工具版本，保留各自输出目录。每个批次有一次版本预检。

```sh
python tests/run_deepseek_1017.py --aliyun --auto-confirm --max-turns 45 --case R33 --case C08 --case C09 --case D04 --case C01 --case C03 --case D06 --case R31 --case R32 --case R34
python tests/check_skill_trials.py <批次目录>
python tests/eval_v2/grade_eval.py grade <批次目录> --out <独立报告目录>
```

R31–R34 对应四段指定文字、邮件提炼、人物实物与原码、指定蓝色大屏。第一项复核脚本检查 D 和 R 题，第二项评估脚本按 C 题全集输出。汇总只选本批实际请求的编号，并把请求后失败的任务计入分母。PHOTO_OVERLAP 仅提示，查看成图另作判断。推荐编号记录只存两位数字，最终实际选型从交付版本的 selection 读取。

## 第二轮回归与计时

[第二轮结果和逐次耗时](V4_DS_ROUND2.md)包含三批同题的真实运行。研发宿主每条请求默认 45 轮，允许 1–65 轮。第一轮复现显式传 --max-turns 15。内部参考值 65 不作为当前默认。案例原始 max_turns 继续用于效率提示，超出提示值和达到本次运行上限分开判断。

研发宿主向真实模型提供 submit_draft 和 revise_draft。后者按顺序应用最多 12 处精确替换，任一原文不唯一或不存在则本批修改不生效。二者按顺序调用保存、渲染硬检、合格后读图，成功读图在下一轮交给同一模型。DS 核对后仍须调用 deliver。本机宿主组合工具不随 Skill 安装包分发。旧原子工具保留用于本地回放。单轮提交的内部动作在 events 的 group 字段标记，时间分开计算。模型调用数读 turns，实际渲染和成品读图读 renders 与 vision_attempts，不能把事件条数当模型调用次数。timing.json 还记录每题上限、工具轮数、输入输出 token 及登记耗时。

## 第一轮回归与计时

见 [第一轮实测](V4_DS_ROUND1.md) 和 [离线验收](V4_OFFLINE_VALIDATION.md)。研发宿主提供 prepare_picker 和 prepare_assets，两者仍代理原有离线 CLI。每题结束打印总秒数、模型往返秒数及渲染检查秒数，在本批目录更新 timing.json。tasks 中 active_ms 为整题耗时，wall_ms 含用户等待，first_candidate_ms 为首次渲染返回，first_valid_ms 为首次硬检通过的候选，task_to_delivery_ms 在未交付时为空。model_ms 与 render_and_inspect_ms 均累计同类调用。delivered_single_request 仅汇总真实 API 单请求登记耗时，含修订的多请求任务查看逐题 telemetry.json 的 rounds。该统计不表示视觉验收。下列六题命令采用第二轮预算。

```sh
python tests/run_deepseek_1017.py --aliyun --auto-confirm --max-turns 45 --case C01 --case C03 --case C08 --case C09 --case D04 --case D06
```

研发宿主优先代理 canvas prepare，分 picker、确认和 assets，老命令仍可用。记录匿名事件偏移、尝试、状态码、工具回包大小、输出量和每轮结果。延迟采用宿主同一单调时钟，用户等待取并集。未提供的队列、首字和资源数据为空。阶段保护为软限时，浏览器 55 秒、成品读图 30 秒，发布预留 25 秒。企业生图工具仍模拟不可用。--recover-registration 后接原会话目录，仅校验摘要并补本地登记，保留原超时和失败记录。

本工具位于 tests，只在研发机或授权的测试环境运行，不进入 SkillHub 分发包。它从本地工作树读取当前 SKILL.md，让 DeepSeek 推荐选型、提交业务字段和调用工具，特殊构图可提交 HTML，使用仓库已有素材、脚本与 Chromium 实际渲染。没有其他模型接管失败请求。

## 运行阿里云 1017

Windows 受限环境如遇 pip 长时间停在证书检查，可在单独的 PowerShell 窗口中设置 `$env:PIP_USE_DEPRECATED='legacy-certs'` 后运行 `python tests/setup_v4.py`。此选项在本次验证的 pip 25.3 上使用内置 CA 证书并保留 HTTPS 校验。若公司软件源需要企业 CA，应按公司配置使用受信任证书。初始化后关闭该窗口即可。

从仓库根目录的交互式终端运行。现有项目环境已实测。新机器建议使用 Python 3.10 以上、OpenAI Python SDK（实测 1.109.1）、Pillow、Playwright 和可启动的 Chromium。可用 PLAYWRIGHT_CHROMIUM_PATH 指定本机浏览器。云端调用会计费。

新机器先运行 `python tests/setup_v4.py`。以下命令假定已激活 .venv，也可以使用 [交接说明](HANDOFF.md) 中的完整解释器路径。工作空间地址优先读取 POSTER_ALIYUN_BASE_URL，其次读取 Git 忽略的 workspace/deepseek/aliyun.local.json。两者都没有时，交互式终端会提示输入，校验通过后仅保存 base_url 字段。填写北京地域百炼工作空间的 HTTPS 兼容接口根地址，路径以 /compatible-mode/v1 结束。不要追加 /chat/completions。

```powershell
python tests/run_deepseek_1017.py --probe
python tests/run_deepseek_1017.py --case C03 --auto-confirm
```

第二条命令自带版本预检，可单独执行。未设置 POSTER_ALIYUN_API_KEY 时在隐藏输入提示下粘贴百炼密钥。不要将密钥写在命令、配置文件或测试数据里。非交互执行由凭据管理器注入环境变量。探测与执行共用本次进程的凭据，渲染子进程只继承必要环境变量。缺少 SDK 时执行 `python -m pip install openai`。

公网测试仅使用可外发的虚构材料。模型请求会发送当前 Skill 指令、测试输入、工具反馈、选中的图像预览和对话历史。即使使用 --no-vision，文案和工具反馈仍会发送。不要输入企业秘密、真实人像、员工信息或受限素材。草稿、DOM 文本和图像会留在本地工作区。

## 模型选择与证据

| 运行方式 | 行为 |
| --- | --- |
| 默认或 --aliyun | 通过 OpenAI SDK 直接调用 deepseek-v4.1-flash-1017，逐轮校验相同标识。失败即停，无版本回退 |
| --public | 改用 DeepSeek 官方 API 和 DEEPSEEK_API_KEY。查询目录，仅选择 1017，未找到就停止 |
| --allow-1214 | 仅供复现旧对照组。显式改用 DeepSeek 官方 API，目录缺少 1017 时允许 deepseek-flash |
| --internal | 仅访问配置的内网网关，只接受 1017。禁止与 --allow-1214 同用 |

先发送一条极短的探测消息，校验通过再发送 Skill。每次模型响应均校验版本和返回名，遇到鉴权失败、版本变化或接口故障不会更换模型。公网 deepseek-flash 在 2026-12-17 对应 1214，服务商可能更新别名。返回只有别名时 evidence 标为 public_alias_2026-12-17_not_pinned。目录名只是当日映射标签。跨日期复验须重新核对官方版本，不能据目录名认定同一快照。

```powershell
python tests/run_deepseek_1017.py --probe --public
python tests/run_deepseek_1017.py --probe --allow-1214
python tests/run_deepseek_1017.py --internal --probe
python tests/run_deepseek_1017.py --internal --case C03 --auto-confirm
```

内网模式使用独立的 POSTER_1017_BASE_URL 和 POSTER_1017_API_KEY，后者也支持隐藏输入。前者应为 HTTPS API 根地址，可带版本前缀，脚本追加 /models 和 /chat/completions。若网关不提供目录，可设置 POSTER_1017_MODEL 跳过目录查询。若返回自定义部署别名，需同时返回可核对的 model_version 完整 1017 标识。仅在内网网关兼容该对话及工具调用协议时使用。若网关不接收 thinking 字段，加 --thinking default。常规测试默认 disabled，可用 enabled 单独对比。

## 常用测试

```powershell
python tests/run_deepseek_1017.py --list
python tests/run_deepseek_1017.py --prompt "制作虚构的春日读书会邀请海报，4月12日15点，地点为湖畔书屋"
python tests/run_deepseek_1017.py --case C03 --case C13 --case C19 --case C23 --auto-confirm
python tests/run_deepseek_1017.py --case C03 --auto-confirm --no-vision --seconds 360
```

- --list 离线列出原有 25 个用例及 4 个独立专项任务。多个 --case 共用探测结果，各自建立会话。C19 至 C22 在同一用例中延续对话和草稿。
- 默认手动选型。终端输出双墙路径和推荐，请打开两张图并输入选择。--auto-confirm 模拟接受推荐，遇到必要追问就记录 NEEDS_USER。C13 预期在渲染前追问，其他意外中止返回非零退出码。
- 默认每条用户请求限 45 次模型交互、3 次渲染、2 次成品看图，按 360 秒目标和 480 秒预算记录。--max-turns 和 --seconds 可调整。计时不含模型预检、手动等待和事后独立评分。时间检查在请求与工具边界执行，单次模型请求超时最多 180 秒，不能保证整个进程精确在第 480 秒退出。
- read_image 以压缩预览图发给当前 DeepSeek。sent_to_verified_model 表示携图请求已获响应，无法单独证明审美判断正确。C23 模拟看图故障，C24 模拟轻微建议，--no-vision 模拟不可用。text2img-drawer 固定模拟不可用，走离线素材或程序化底图。
- 仅模拟通道 A。使用受限工具调用、工作区附件和本地登记，没有连接内网前端、企业生图服务或完整 DeerFlow 容器。真实部署的工具等待、系统提示、设备与视觉服务都可能改变结果。

## T01、T02 真实专项回归

使用 `tests/eval_v2/skill_trials.jsonl` 的四个虚构任务，保留原开发集与留出集不变。模型只收到用户文案、当前 Skill、宿主提示和工具反馈，`check` 与 `charts` 仅供事后验收。

```bash
python tests/run_deepseek_1017.py --aliyun --auto-confirm --case A01 --case D02 --case D04 --case D06
python tests/check_skill_trials.py "<上一步 Run 目录>"
```

- A01 检查四条时间与议题、地点及活动时段。D02 检查两场相同时间的日期和地点。D04 检查五项原始精度及进度环弧长。D06 检查百分制横条及按人数计算的环图扇区。专项复核器只检查批次内实际运行的用例，缺少用例不能计为四项通过。完整批次应看到四行，分别核对 `status` 与 `passed`。
- 复核器不调用模型，不修改原图。核验版本、双墙确认、看图回传、登记版本、PNG 与 JPG、最终 HTML 对应的可见字段和图元。图表断言读取真实元素，不采用 `metadata` 自报的数量。项目文字相对近似不透明底色的最低对比度需达到 4.5∶1，未覆盖复杂叠色与所有扇区标注。仍需逐张看成品，确认对比度、实际可读性及未被结构化规则覆盖的文案。
- 测试宿主支持原生参数数组，兼容旧的 JSON 字符串。独立 `chart` 工具将结构化参数转给同一个 `canvas_tools.py chart`。保留会话内 SVG，模型只拿到 `embed`、类型、原因、数量和数据摘要。宿主自动装配本地字体、已取得的色板及引用的 SVG。额外记录参数类型、数量、受控状态码、工具名与耗时，禁止把密钥、原始消息或思考过程写入遥测。
- 多轮测试按同一任务、模型版本、看图配置、选型方式和预算另开会话。每轮单独记录通过数，不拼接不同轮次的最好结果。旧版通用 `grade_eval.py` 仅用于原有 C 系列。

## 复查与比较

终端 Run 行给出批次目录。每个用例单独保存 draft_vN.html、dom_N.json、poster_final.png、poster_final_share.jpg 和 telemetry.json。poster.html 与 poster.png 供现有评测器使用。HTML 内嵌素材与字体，批量测试需留出磁盘空间。对照优化前后时，固定用例、模型版本证据、思考模式、选型方式与看图配置，并记录代码提交和工作树变更。skill_sha256 只覆盖读取的指令文本。

以下示例对最近一次 1017 批次复渲染。需要对比指定批次时，将 $run 换成对应 Run 路径。仅对用例库中的任务评分。请核对 telemetry.json 的 endpoint 为 aliyun，以区分其他来源的 1017。

```powershell
$run = (Get-ChildItem -Directory workspace/deepseek/DeepSeek-V4.1-Flash-1017 | Sort-Object Name -Descending | Select-Object -First 1).FullName
python tests/eval_v2/grade_eval.py grade "$run" --only-present --out "$run/evaluation"
```

先看 status、source、returned_model、evidence 和 verified_turns。再看 rounds 中每轮的 first_valid_ms、active_sec、vision、within_360 和 within_480。events 区分模型与本地工具耗时。prompt_tokens 与 completion_tokens 是每次请求累加的用量，不能直接当作独立上下文长度。评分报告中的 1 倍画布尺寸和终稿的 2 倍像素尺寸口径不同。

| 异常 | 排查方法 |
| --- | --- |
| NO_1017_IN_CATALOG | 核对部署名称。接受公网别名时显式使用 --allow-1214 |
| RESPONSE_NOT_VERIFIED_1017 或 VERSION_MISMATCH | 核对网关响应的 model 和 model_version，结果不计入对应版本 |
| HTTP_401、HTTP_403 或 HTTP_429 | 分别核对凭据、权限和限流状态 |
| TIME_BUDGET、TOOL_TIMEOUT 或 TURN_LIMIT | 打开 telemetry.json 查看最后一次成功的工具和耗时，检查是否反复重绘 |

## 首次实测记录

2026-12-17，阿里云 1017，C03 自动确认，关闭思考。12 轮模型响应均返回 deepseek-v4.1-flash-1017。共 15 次工具调用、2 次渲染和 2 次成品预览回传。首张合格图 18.681 秒，完成登记 31.147 秒。底图库调用一次报错后模型使用程序化底图。终稿 2160 × 3840，独立复渲染通过。四组时间和议题均保留，但模型增加了原文未提供的“智造方向展望”等内容，事实保真仍需单独检查。此样本仅用于测试，无法推算内网性能。

2026-12-17，工作树基线 f940741。C03 公网返回 deepseek-flash，按当日官方映射归入 1214。自动确认、关闭思考、真实预览回传。首张合格图 19.408 秒，登记完成 22.364 秒。共 10 次模型交互、13 次工具调用、1 次渲染。终稿 2160 × 3840。独立评分 1/1 通过，DOM 零错误、零警告。议程时间与内容四组均保留，但标题和主办方重复，后续需单独复核信息层级。单个用例无法推算内网 1017 或全量用例的时延分布。

离线验证运行 `python tests/test_deepseek_1017_host.py`。13 个测试覆盖新机配置、SDK 请求、凭据隔离、版本校验、工具约束和真实浏览器两轮渲染。离线回放不算模型实测。
