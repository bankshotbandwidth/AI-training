# `byd-poster-maker` 黄金评测集（Eval v2 · Outcome-First）

## V4 的评测口径

优先验证 delivery.json、文件摘要、版本、原 PNG/JPG 及真实尺寸。历史稿需 telemetry.json 明确 delivered 并有固定文件名的原 PNG。仅有 HTML、任意图片、损坏的回执均不算成功。复渲单独写 verified_pngs。未评估的门槛写入 unassessed，首版、失败、登记、等待与分位数见 grade_report.json 的 cohorts。澄清待答、取消、改字、换色单列。每个明确选版任务只计一批预览，计入总耗时并分别记录候选数和主稿渲染数。参见 [V4 验收记录](../../docs/V4_OFFLINE_VALIDATION.md)。

> **设计原则**：只测最终交付结果与效率（Grade Outcomes, Not Paths），**完全解耦实现路由**——同一套评测集可用于公平横评 **`v1` vs `v2`**，以及**当前模型 vs 未来下一代模型**。

---

## 一、目录结构

| 路径 | 说明 |
| :--- | :--- |
| `cases.jsonl` | **25 条五象限黄金用例**（18 条 `dev` 开发集 + 7 条 `holdout` 盲测集） |
| `fixtures/` | 6 份零隐私写实评测素材（即梦 5.5 虚拟讲师照 2 张、文创奖品图 3 张、确定性可扫二维码 PNG 1 张） |
| `grade_eval.py` | **三层自动评分器 & Pairwise 盲测生成器** |

---

## 二、25 条用例五象限分布

1. **Q1 标准高频基线（6 条，`C01`–`C06`）**：社招、内部活水、议程、邀请函、产品上线、安全合规；
2. **Q2 复杂多模态硬骨头（6 条，`C07`–`C12`）**：1:1 非白底讲师照、3:4 竖版讲师照+二维码、双场次+3 奖品实拍图+上传二维码截图、6 岗位长图、`16:9` 大屏、`2.35:1` 公众号头图；
3. **Q3 红线与对抗陷阱（6 条，`C13`–`C18`）**：极模糊输入追问门禁、去部门化与无码默认关闭、腾势/仰望 Opt-In 品牌 SVG、故意传不存在的图片路径、易寡字/易重复抬头输入；
4. **Q4 多轮真实微调（4 条，`C19`–`C22`）**：改时间锁版微调、追加讲师照与二维码、切换品牌 VI、多轮回滚；
5. **Q5 故障注入与韧性（3 条，`C23`–`C25`）**：多模态 502 放行、多模态超重试上限放行、中文/空格/括号路径兼容性。

---

## 三、快速使用方法

### 1. 跑完被测版本后，运行 Layer 1 + Layer 2 自动硬门禁评分
将某个版本（如 `v1` 或 `v2`）的各用例产物按 `<run_dir>/<case_id>/poster.html`（及可选 `telemetry.json`）归档后运行：

```powershell
python tests/eval_v2/grade_eval.py grade workspace/eval_runs/v2 --out workspace/eval_reports/v2 --only-present
```

自动输出 `grade_report.json` 与 `grade_report.md`，核查：
- DOM 物理硬检（0 Error、0 外链、无缺失图片、无跨块重复、无底部死白失衡）；
- DOM 真实 `renderedText` 零遗漏（`must_contain` / `must_not_contain`，彻底杜绝 OCR 误判）；
- 上传图片是否真实嵌入有效 `<img>`、二维码/品牌 SVG 是否符合预期、画幅比例是否正确；
- 工具轮次与渲染次数是否控制在预算内。

### 2. 生成 Layer 3 Pairwise 盲测对比包（v1 vs v2 或 旧模型 vs 新模型）
```powershell
python tests/eval_v2/grade_eval.py ab workspace/eval_runs/v1 workspace/eval_runs/v2 --label-a v1 --label-b v2 --out workspace/eval_ab
```

自动随机互换左右位置生成 `blind_<case_id>.jpg` 盲测对比图、`ab_scorecard.md` 评分表及隐藏答案 `blind_answer_key.json`，交由独立高阶 VLM 或设计师盲选后即可算出客观 **Win Rate（净胜率）**。
