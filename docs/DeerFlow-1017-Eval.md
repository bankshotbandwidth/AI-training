# DeerFlow + DeepSeek-V4.1-Flash-1017 桌面智能体模拟评测环境

本评测框架直接移植自 `byd-ppt-maker` 的严格 1017 + DeerFlow 主 Agent Harness，用于在本机真实模拟内部桌面智能体产品运行 `byd-poster-maker-v5`，并无缝对接 `tests/eval_v2/` 的 25 条黄金评测集与自动评分器。

> 所有评测代码均位于 `tests/eval/` 与 `tests/test_deerflow_eval.py`，仅用于研发评估，**不会进入 SkillHub 发布包**。

---

## 一、架构与文件说明

| 文件 | 作用 |
| :--- | :--- |
| `tests/eval/local_poster_tools.py` | 受限本地工具适配层：封装 `read_file`、`write_file`、`poster`（仅白名单 `poster_cli.py` 6 个子命令）、`read_image`、`text2img-drawer`，强制路径安全边界与环境变量脱敏 |
| `tests/eval/run_1017.py` | 严格 DeepSeek-V4.1-Flash-1017 客户端与评测底座：强制 `/models` 精确版本核验、逐轮 `response.model` 核验、支持百炼/官方/内网网关、自动加载 `eval_v2/cases.jsonl` 与 `fixtures/` |
| `tests/eval/run_deerflow.py` | 真实 [DeerFlow Lead Agent](https://github.com/bytedance/deer-flow/blob/495743ea16269ae6c6cbd743b8661ca10bf8d826/backend/packages/harness/deerflow/agents/lead_agent/agent.py) 装配器：注册 `/mnt/skills/public/byd-poster-maker-v5/SKILL.md`、RBAC 工具白名单授权、`LocalSandboxProvider` 路径映射与原生摘要中间件 |
| `tests/eval/run_deerflow_suite.py` | 批量并发套件：按 `smoke` / `dev` / `holdout` / `q1..q5` / `all` 或指定用例 ID 并发执行，自动保存每次导出快照并支持一键导出为 `eval_v2/grade_eval.py` 评分目录 |
| `tests/test_deerflow_eval.py` | 离线单测：校验 25 条用例加载、路径越界拦截、CLI 封装，以及基于 Mock 模型的真实 DeerFlow Agent 图离线冒烟（不发网络请求、不花费用） |

---

## 二、首次安装 DeerFlow 虚拟环境（换电脑 / 家里台式机通用）

需 Python 3.12 及本机已安装的 Playwright 浏览器（虚拟环境装在被 `.gitignore` 忽略的 `workspace/deer-eval` 下，不提交 Git）：

```sh
V=workspace/deer-eval
mkdir -p "$V"
git clone --no-checkout https://github.com/bytedance/deer-flow.git "$V/src"
git -C "$V/src" checkout --detach 495743ea16269ae6c6cbd743b8661ca10bf8d826
python3.12 -m venv "$V/venv"
D="$V/venv/bin/python"
U="$V/venv/bin/uv"
"$D" -m pip install uv==0.13.17
"$U" export --project "$V/src/backend" --package deerflow-harness --no-dev --frozen --no-emit-workspace --format requirements-txt -o "$V/locked.txt"
"$U" pip install --python "$D" -r "$V/locked.txt" playwright==1.58.0
"$U" pip install --python "$D" --no-deps "$V/src/backend/packages/extension-api" "$V/src/backend/packages/harness"
```

> 若本机已有 `ppt制作skill/byd-ppt-maker/workspace/deer-eval/venv/bin/python`，也可以直接复用该解释器运行下面的命令。

---

## 三、离线验证（零费用、不联网）

```sh
D=workspace/deer-eval/venv/bin/python
"$D" tests/test_deerflow_eval.py -v
"$D" tests/eval/run_deerflow_suite.py --list
```

---

## 四、真实模型运行（DeepSeek-V4.1-Flash-1017）

### 1. 配置网关与密钥（仅通过环境变量，严禁写入代码或提交 Git）

**百炼北京工作空间：**
```sh
export DS1017_BASE_URL="https://llm-<你的工作空间ID>.cn-beijing.maas.aliyuncs.com/compatible-mode/v1"
export DASHSCOPE_API_KEY="sk-..."
```

**内网 OpenAI 兼容网关：**
```sh
export DS1017_BASE_URL="https://gateway.example.invalid/v1"
export DS1017_API_KEY="..."
```

### 2. 先跑探针确认模型版本锁定为 `deepseek-v4.1-flash-1017`
```sh
"$D" tests/eval/run_deerflow.py --probe
```

### 3. 跑单条黄金用例或自定义海报任务
```sh
# 跑 eval_v2 中的单条用例（支持前缀如 C01、C07、C13、C19）
"$D" tests/eval/run_deerflow.py --case C01
"$D" tests/eval/run_deerflow.py --case C07

# 跑自定义提示词 + 本地附件
"$D" tests/eval/run_deerflow.py --prompt "做一张技术分享海报..." --input path/to/photo.jpg
```

### 4. 批量并发跑分 + 一键对接 `eval_v2/grade_eval.py` 自动评分
```sh
# 3 题快速冒烟（C01 社招 + C07 讲师照 + C13 模糊追问）
"$D" tests/eval/run_deerflow_suite.py --run smoke --jobs 3 --export-eval-dir workspace/eval_runs/v5.3_deerflow

# 跑整个 dev 集或全部 25 题
"$D" tests/eval/run_deerflow_suite.py --run dev --jobs 4 --export-eval-dir workspace/eval_runs/v5.3_deerflow

# 对产出运行 Layer 1 + Layer 2 自动硬门禁评分
"$D" tests/eval_v2/grade_eval.py grade workspace/eval_runs/v5.3_deerflow --out workspace/eval_reports/v5.3_deerflow --only-present
```

每次运行的详细日志、工具轨迹、耗时、Token 消耗保存在 `workspace/ds1017/<运行目录>/report.json`，模型原始回复在 `answer-N.md`，不会持久化 API 密钥或思考过程 `reasoning_content`。
