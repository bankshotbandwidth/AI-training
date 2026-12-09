# 内部桌面智能体实测问题汇总、精简与源码核查报告

> **来源**：综合内部桌面智能体在「培训宣传（上传讲师照片）」与「行政通知（坪山活动）」两轮真实场景实测反馈（原始笔记见根目录 `问题清单.txt`），并逐条对照当前仓库源码完成事实核查。
> **整理日期**：2026-12-09

---

## 一、总体准确性评估（内部 Agent 总结是否准确？）

**总体准确度约 85%，核心问题定位非常精准，直击当前 Skill 的真实短板**：

| 结论分类 | 涉及条目 | 源码核查结果 |
| :--- | :--- | :--- |
| ✅ **100% 实锤准确** | 6 原型无讲师槽位、静默截断条目、缺失图片仍 `pass`、未知字段静默丢弃、`framed_cutout` 无 `object_position`/`fit`、`guest_wall` 写死 82px、`--archetype` 在 `compose` 下静默无效、`manifest.json` 后 40 张缺 `slot_style`、`--scale` 仅支持 `int`、多模态 OCR 假循环 | 全部在对应源码行号 100% 复现。 |
| ⚠️ **部分准确 / 需补充视角** | `multi_variant.py` 丢内容、`SKILL.md` 13.8KB 被宿主截断、多模态自检阻塞导出 | `SKILL.md` 虽写了路由前提，但脚本缺入口防呆校验；同时 `SKILL.md` 第四步让多模态查“文案完整”确实诱发了 OCR 幻觉循环。 |
| ❌ **内部 Agent 误判（1 条）** | 称 `patch_poster.py init` 不落快照导致 `rollback --rev 1` 必失败 | **源码不符**：`scripts/patch_poster.py` 第 85–87 行与第 250–252 行显示，`init` 调用 `render_session()` 时**确实会写入 `snapshots/state_v1.json`**（E2E 测试已覆盖）。大概率是该 Agent 绕过 `init` 或传入了含旧 `render_history` 的 JSON。 |

---

## 二、精简分类问题清单（去重合并后 4 大类 · 13 项）

### A 类：校验与防呆漏洞（P0 · 最危险，会放行“假 PASS”废图）

| 编号 | 问题 | 源码证据 | 影响 |
| :--- | :--- | :--- | :--- |
| **A1** | **图片路径失效静默蒸发仍 `pass: true`** | `compose_blocks.py:282-283`、`layout_archetypes.py:109` 路径不存在直接 `return ""` | 讲师照片/底图没上屏，DOM 报告仍全绿。 |
| **A2** | **未识别字段 / 拼错积木类型静默丢弃** | `compose_blocks.py` 无 `btype` 白名单报错、无 brief schema 校验 | 写入 `lecturer`、`prizes`、`media_gallary` 无任何提示。 |
| **A3** | **6 原型硬截断条目静默丢内容** | `layout_archetypes.py:190/242/297/344/386/437` 写死 `[:4]` / `[:3]` | 超过 3~4 条时内容静默消失，`render_and_inspect.py` 仍 `pass: true`。 |
| **A4** | **`multi_variant.py` 误接 `compose` brief 产空壳** | 未校验 `brief` 是否含 `blocks` / 缺 `items` | 渲染出只有大标题的空壳，却报 `all_pass: true`。 |
| **A5** | **缺少跨块重复信息条目检测** | `render_and_inspect.py:180` 仅查顶部 `DUPLICATE_HEADER_TEXT` | 正文卡片间、标题与副标题/摘要/页脚出现重复条目时无法拦截。 |

### B 类：人物/讲师与排版均衡能力缺口（P0 · 培训/高密度场景刚需）

| 编号 | 问题 | 源码证据 | 影响 |
| :--- | :--- | :--- | :--- |
| **B1** | **6 大原型无讲师/人物槽位且无双层叠加** | `layout_archetypes.py` 无 `lecturer`/`speaker`/`portrait`；`hero_path` 直接替换底图 | 培训海报无法在保持高审美底图的同时放讲师照片，逼得 Agent 手写 HTML。 |
| **B2** | **`framed_cutout` 必切人像且无裁切控制** | `compose_blocks.py:297` 写死 `object-fit: cover`，无 `object_position`/`fit` | 方形/竖版讲师照塞入横框必切额头下巴，横图切主体。 |
| **B3** | **`compose` 审美断层 & 排版不均衡缺乏量化检** | `guest_wall` 头像写死 `82×82px` 圆形（`compose_blocks.py:197`）；硬检无留白比/块间距均衡度指标 | 主讲师撑不起视觉重心；高密度信息卡片流易出现上下失衡、局部拥挤或大块空洞。 |

### C 类：命令、数据与文档不一致（P1 · 导致 Agent 反复绕行浪费轮次）

| 编号 | 问题 | 源码证据 | 影响 |
| :--- | :--- | :--- | :--- |
| **C1** | **`patch-style --archetype` 在 `compose` 下静默无效** | `patch_poster.py:131` 仅 `if archetype and eng == "archetype":` 生效 | 命令返回成功但图无变化，Agent 反复重试。 |
| **C2** | **`patch-text` 文档未说明 `compose` 路径语法** | `SKILL.md:103` 仅示例 `items[0].time`，未提 `blocks[N].items[0].time` | 在 `compose` 引擎下照抄示例直接 `IndexError`。 |
| **C3** | **`manifest.json` 后 40 张底图缺 `slot_style`** | 实测 8 大场景 `sc01_11~sc08_15` 共 **40 条**缺失 `slot_style` | 任何读取 `hero["slot_style"]` 的脚本或探测逻辑直接 `KeyError`。 |
| **C4** | **`render_and_inspect.py --scale` 仅接受 `int`** | `render_and_inspect.py:315` `type=int` | 传入 `--scale 1.5` 等浮点数直接报错。 |

### D 类：Agent 闭环、多模态阻塞与宿主适配（P0/P1 · 决定稳定性与轮次）

| 编号 | 问题 | 根因 | 优化方向 |
| :--- | :--- | :--- | :--- |
| **D1** | **多模态 OCR 幻觉死循环 + 自检不通过阻塞导出** | `SKILL.md` 第四步让多模态核查“文案完整性”，且未明确“超重试/502 必放行导出” | **文案核验改由 DOM `innerText` 精确比对**；多模态只查视觉（对比度/留白/遮挡/畸变）；`Max Retry <= 2` 或 502 时**必须放行交付 PNG，严禁阻塞导出**。 |
| **D2** | **`SKILL.md` 13.8 KB 触发宿主读取截断** | 内部宿主 `read_skill_file` 有单次返回长度上限，导致第一/二步丢失 | 精简 `SKILL.md` 主干至 `< 7 KB`（核心流程+硬红线+命令速查），详细字段与长规范下沉 `references/`。 |
| **D3** | **路径含中文/空格/括号与相对路径歧义** | `SKILL.md` 写相对路径且未加引号 | 命令模板统一加双引号，明确区分 `<SKILL_ROOT>` 与 `<SESSION_DIR>`。 |

---

## 三、明确不属于 Skill 的问题（无需改动 Skill）

1. `multimodal_understanding` 服务端偶发 `502`（Skill 侧只需做好优雅降级、不阻塞出图）；
2. 讲师原照背景非纯白（`near_white` 低）无法阈值自动抠图（应通过优雅画框 + `fit`/`object-position` 呈现，不强求抠图）；
3. `patch_poster.py init` 不落快照（核查为内部 Agent 误判）。

---

## 四、推荐分阶段修复优先级（Roadmap）

1. **第一批（P0 · 立即修，消除“假 PASS”与阻塞）**：
   - **A1/A2/A3/A4/A5**：补齐图片路径存在性硬报错（`MISSING_ASSET`）、未知字段/积木类型校验、`layout_archetypes` 超条目显式报错/拒截断、`multi_variant` 拒收 `compose` brief、新增**跨块重复条目检测（`DUPLICATE_CONTENT_TEXT`）**与 DOM `innerText` 文案清单输出；
   - **D1/D2**：改造 `SKILL.md` 第四步（DOM 查字 + VLM 只查视觉 + 严禁阻塞图片导出），并精简 `SKILL.md` 体积避免宿主截断。
2. **第二批（P0 · 培训/人物场景核心能力升级）**：
   - **B1/B2/B3**：为培训/活动场景新增**讲师/人物前景模块**（支持 `bg_hero` + 讲师立牌/圆角人像卡片双层结构）；给 `framed_cutout` 开放 `fit`（`cover`/`contain`）与 `object_position`（默认人像 `center top` 防切头）；`guest_wall` 开放头像尺寸与形状参数（支持主讲师大卡模式）；在 `render_and_inspect.py` 增加**排版均衡度检测**（大块空白占比/异常块间距告警）。
3. **第三批（P1 · 命令与数据一致性打磨）**：
   - **C1/C2/C3/C4**：`patch_poster.py` 对 `compose` + `--archetype` 给出清晰错误提示；补齐 `manifest.json` 40 条缺失的 `slot_style`；`--scale` 改为 `float`；文档补齐 `compose` 的 `blocks[N]...` 路径示例与引号规范。
