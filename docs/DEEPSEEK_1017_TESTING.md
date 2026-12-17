# T00 · 用 DeepSeek 回归海报自由画布

本工具位于 tests，只在研发机或授权的测试环境运行，不进入 SkillHub 分发包。它从本地工作树读取当前 SKILL.md，让 DeepSeek 决定选型、文案、HTML、工具调用和修订，使用仓库已有素材、脚本与 Chromium 实际渲染。没有其他模型接管失败请求。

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

- --list 离线列出 25 个现有用例。多个 --case 共用探测结果，各自建立会话。C19 至 C22 在同一用例中延续对话和草稿。
- 默认手动选型。终端输出双墙路径和推荐，请打开两张图并输入选择。--auto-confirm 模拟接受推荐，遇到必要追问就记录 NEEDS_USER。C13 预期在渲染前追问，其他意外中止返回非零退出码。
- 默认每条用户请求限 15 次模型交互、3 次渲染、2 次成品看图，按 360 秒目标和 480 秒预算记录。--max-turns 和 --seconds 可调整。计时不含模型预检、手动等待和事后独立评分。时间检查在请求与工具边界执行，单次模型请求超时最多 180 秒，不能保证整个进程精确在第 480 秒退出。
- read_image 以压缩预览图发给当前 DeepSeek。sent_to_verified_model 表示携图请求已获响应，无法单独证明审美判断正确。C23 模拟看图故障，C24 模拟轻微建议，--no-vision 模拟不可用。text2img-drawer 固定模拟不可用，走离线素材或程序化底图。
- 仅模拟通道 A。使用受限工具调用、工作区附件和本地登记，没有连接内网前端、企业生图服务或完整 DeerFlow 容器。真实部署的工具等待、系统提示、设备与视觉服务都可能改变结果。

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

离线验证运行 `python tests/test_deepseek_1017_host.py`。11 个测试覆盖新机配置、SDK 请求、凭据隔离、版本校验、工具约束和真实浏览器两轮渲染。离线回放不算模型实测。
