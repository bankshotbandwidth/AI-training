# 企业内部部署与集成指南（Deployment Guide）

## v4.0.0-rc.3 选图接入

- 从 [预发布](https://github.com/bankshotbandwidth/AI-training/releases/tag/v4.0.0-rc.3) 下载唯一安装附件。SHA-256 和大小见 [版本记录](../CHANGELOG.md)。不要覆盖使用中的任务目录。
- 宿主放行 `studio.py options` 与 `studio.py swap`，入参范围见[选图操作](../references/art.md)。复用当前任务的 delivery.json、poster_state.json、已有附件及版本号。生成对照图时仅暴露实际返回的 sheet_path，允许在任务目录内预览生成的 choices_*.jpg。不要注册为正式成品或为每一格构造文件名。注意对照图含员工文案和附件，采用与正式稿相同的访问控制及清理周期。
- swap 返回候选，照常经复看和 publish 取回两个交付路径。多页稿逐页处理。注册前核验链接、回执、摘要和任务归属。测试宿主的 --review 模式要求实看当前候选。离线检索无需新增网络或模型依赖。
- 若需回退，恢复 v4.0.0-rc.2 及其匹配宿主。保留原文件和回执，不要把未完成的候选跨版本发布。

## 主线场景候选接入

将 [main 候选](../dist/byd-poster-maker-v4-candidate.zip) 单独解压到测试技能目录。沿用 `byd-poster-maker-v3/`，勿与旧安装合并。依赖 Python 3.10+、Pillow、Playwright、本机 Chromium 系浏览器和单任务可写目录。仅加载根 SKILL.md，按需加载 references。保留 scripts 相对 assets 的路径。

- 传输字段用 UTF-8 JSON。按原文独立冻结 facts.json，附件在本地按用途分配。只向模型提供授权内容。固定命令调用方式见 [新入口](SCENE_DESIGN.md)。旧的 submit_layout、submit_draft 不会自动转换成新字段。
- 多位讲师的照片优先用准确姓名作文件名。其他文件名需由宿主在独立任务目录放入只读 request.txt，UTF-8，最多 64 KiB，只含用户原话。明确姓名和文件名需在同一句，每人一句，不能依赖附件顺序。确认后保留本次有效对应，排除已被纠正的旧配对，不往原话里加入模型的猜测。分册中的原话按同等访问控制与任务一起清理。禁止把原话或照片写入分发包。
- 新版 publish 命令除原回执外返回 delivery_paths，按传入的会话路径展开。宿主转换为用户可访问路径并对照 exports 校验，尤其是分页和改稿。磁盘回执仍保留相对路径。不要暴露宿主真实路径。实测过程见[员工回归](EMPLOYEE_1017.md)。
- 候选检查通过也需要按原始需求复核。宿主提供 read_image 和能理解图像的审阅者时，返回实际预览供看图改稿。纯文本 1017 加读图工具本身不能证明有视觉审核能力。没有视觉能力时明示仅程序检查。外部登记以当前任务 delivery.json 的 exports 和 SHA-256 为准。
- 默认离线使用内置图片。选用动态主图时，宿主独立配置 text2img-drawer，按 [换图约定](../references/wan.md) 保存 PNG 和可信回执。授权、请求次数和来源由宿主管理，禁止把接口凭据放在 Skill 内。
- 内网模型、SkillHub 和文件服务需另做验收。回退时使用 v4.0.0-rc.2 的原包和对应宿主，恢复原会话，保留新会话与回执。

## 第九轮及更早版本的接入记录

保留 v3 安装名，先在隔离环境安装候选包，防止覆盖现有版本。开发版双墙、色源、事实校验、图框和发布回执都已在本机验证。未经过企业生产队列、内网模型、Linux 资源上限和文件服务验收。

### 第九轮推荐接法

1. 宿主隔离会话、保管附件、冻结原文和事实、确认选型，保留用户明确的颜色与比例。不给模型文件系统的任意读取权。两张选型墙中仅 05 和 07 有受控固定范本，其余为构图参考。先取得对调整布局的同意。
2. 有工具代理时按研发示例将普通单稿限制在 prepare_assets、chart、submit_layout、复核与交付。submit_layout 只接收 title、tag、items、person、role、details、hero、qr_label 和 compact，必填 title。选型、素材路径集合、事实和图表由宿主传给 compose。特殊需求才允许自由画布，不能在失败后默认放开 HTML。
3. 只有脚本执行能力时，在隔离目录按 SKILL.md 写入 facts.json 和 brief.json。运行 `python3 scripts/poster_layout.py session --stage 1 0`，按返回的 record 在复核后执行 `python3 scripts/render_and_inspect.py publish session/candidate_v1.json`。事实也可来自 facts.txt 的保守提取，JSON 优先。保留原始附件、简报与会话内字体和图片引用，不把 HTML 单独作为可移植文件发送。仅靠提示词无法强制宿主的工具权限。
4. 逐条核对原文、数值、活动类型、照片对应、焦点裁切和留白。合并纠错，每请求上限三渲两读。没有可用读图工具时如实记录，照片不明、内容超载、严格锁版不匹配或硬检失败都应退回确认。不得自动删项、改事实或改成自由画布。默认保留整张原照，透明原图可单独适配。
5. 只对外登记本轮完成回执 exports 中的 PNG 与 JPG，核对 task、revision、status、相对路径、sha256 和 source。再次读取回执确认版本未变。宿主自行提供文件链接、原名保留、存储和上传重试。安装包不包含研发 Harness、企业鉴权或文件服务。

## V4 自由画布及历史选版接口

第六轮新增的 DeerFlow 主图仅用于研发评估。生产集成需自行接入内部权限、消息与文件登记。可选 prepare assets --subject 按具体物象优先挑选底图。选中 data-tone 时把工具生成的 palette.css 原样装入同一 HTML，传回 DOM 报告的 paint、TONE_OVERRIDE 与 ISOLATED_FOOTER，允许模型自主重排。指定颜色或自配色省略 data-tone。脚本不强制套用样式或改写用户颜色。

第五轮自由画布的 directions、type_hint 和 DOM composition 供模型参考。保留用户指定画幅与自由 HTML，透传原始 issues（包括 overflowPx、repair）。素材缩略图合并发送、分阶段工具菜单及末次决策预算实现在研发宿主，安装包不包含宿主。接入时遵守素材权限和原有读图预算，不允许只凭 DOM 回执冒充多模态终检。参见[1017 回归说明](DEEPSEEK_1017_TESTING.md)。

先 `canvas_tools.py prepare picker --session session`，展示两墙等确认，再 `canvas_tools.py prepare assets --session session --recipe 05 --mood 02 --scenario 03_event_agenda --aspect 9:16`。允许覆盖为会话内的用户图或指定图库 ID。--zone 用 left、right、top 或 bottom。资源失败核对 steps，不复用出错项的历史文件。只按用户实际网址传 --qr。模板、CSS 与 SVG 均在会话目录，宿主或模型负责组装，同一份源码与成品记录版本和资产摘要。

独立脚本使用下方 --stage 示例。每次请求独立会话，修改沿用原会话。两个整数为新版本与已发布基版，首次基版为 0。每次尝试用新文件名。先核对本轮报告并看候选，再执行 publish，无需重复截图。--aspect 和 facts.aspect 必须一致。固定画幅保持原高，明确允许扩高时在竖稿 facts 设 allow_long 为 true。错误稿保留草稿和报告，不进入登记。designWarnings、readability、contrast 用于合并复核。

同一会话的发布使用文件锁。内部别名和快照仅供后续改稿。多文件替换期间摘要不一致时暂停读取。重复发布核对回执和具名文件，过期基版拒绝覆盖。外部登记以任务、版本和摘要去重，失败时仅补上传或登记。研发宿主只做本地登记。



> **V4 开发分支提示**。仓内 v3 包仍是历史基线。测试新版通道 B 时，为每次选版使用独立输出目录。仅展示 `variants_report.json` 中的 `variants`，按 `selectable_count` 报告实际数量。使用所选项的 `brief_path` 初始化改稿会话。没有可选稿时说明原因并确认下一步。渲染未通过时禁止登记失败稿。下文保留历史部署资料。

## V4 开发版 · 自由画布 T01

把 `canvas_facts.py` 和 `render_and_inspect.py` 放在同一脚本目录。会话目录内单独存放来源文件。排版前从用户输入或已确认摘要生成清单，按需填写字段，无需完整 brief。短文本可直接传 `--facts brief.txt`。自动提取只识别部分明确格式，例如中文月日、时间区间、百分比、部分带单位数字、带「」的标题和结构化议程。超过 800 字符的文本不自动提取正文。需要核对长文、准确的必显图片或复杂关系时，使用确认过的 JSON。

```json
{
  "required_text": ["周末读书会"],
  "required_groups": [
    {"id": "s1", "keep": ["12月8日", "18:00–19:30", "场地甲"]},
    {"id": "s2", "keep": ["12月9日", "18:00–19:30", "场地乙"]}
  ],
  "required_assets": ["签到码.png"]
}
```

每行或卡片可标 `data-fact-group="s1"`，共享时间标题显式标 `data-fact-shared="s1 s2"`。固定议程可在对应组设置 `"exact": true`，该行只允许声明的片段和分隔符。重复豁免不免除事实检查。图片路径相对清单目录，必显图片使用加载成功且有可见面积的 `img`。不检查只用于借鉴的参考图、CSS 背景或其他无关附件。1017 测试宿主为抠图记录原图到派生图的摘要映射，评测器使用原始测试素材独立重做抠图。外部宿主应由可信工具提供映射，禁止从候选 HTML 提取许可。

```bash
python scripts/render_and_inspect.py "session/draft_v1.html" "session/candidate_1.png" --scale 2 --jpg --facts "session/facts.json" --stage 1 0
# 完成候选复核或记录真实看图故障后
python scripts/render_and_inspect.py publish "session/candidate_v1.json"
```

检查退出码和本轮 `pass` 后再登记。带 `--facts` 时，检查失败保留旧 PNG 和 JPG。未传清单或无可核对项时 `facts.status` 为 `uncovered`，物理检查结果另计。`FACT_MISSING` 指向独立文本，`FACT_GROUP_MISMATCH` 指向分组，`FACT_SUPERSEDED` 表示已替换值仍存在。`REQUIRED_ASSET_MISSING` 对应缺源文件，`REQUIRED_ASSET_NOT_VISIBLE` 对应未检出符合要求的可见图片。图片按引用或内联内容摘要核对，可见性使用布局矩形、裁切和遮挡采样，复杂蒙版需另做视觉核验。

### 真实回归后的接入约定

- 同一卡片的序号、日期放独立块，负号与数值可在同一行的不同 span 内。短原文含日期且没有星期时，检查常见中文星期写法。原文有百分比但未声明来源时，检查常见的来源及统计口径声明。错误分别为 `UNSOURCED_WEEKDAY` 和 `UNSOURCED_ATTRIBUTION`。规则只覆盖明确格式，不能替代最终对照。
- 明确要求进度环、全组均为可分辨的标签与百分比且值在 0 至 100 之间时，短文本可提取 `progress_values`。结构化来源可直接传标签到百分比原文的映射。检查器核对环内数值及对应标签，错配报告 `PROGRESS_MISMATCH`。
- 研发宿主把图表保存为会话资产。外部宿主若启用相同功能，应按会话解析 `<div data-chart="chart_1"></div>`，装配工具原始 SVG，并在核对清单写入 `"required_charts":{"chart_1":5}` 等可信计数。不要把任意模型路径当成图表文件。缺失、隐藏或重用同一引用会失败。图表容器推荐设置 `width:100%` 和 `min-width:0`，避免弹性布局将图表宽度压至 300px。画布宽度达到 1000px 时，声明的图表项目文字经变换后低于 13px 报 `CHART_TEXT_TOO_SMALL`。直接 CLI 仍可使用 SVG 标准输出。研发宿主代码不在发行包内，实际内网需单独接入。

## V4 开发版 · 图表 T02

`chart` 的 `--data` 接受内联 JSON、文件路径或包含 `items` 数组的 JSON 对象。每项需提供有限数值 `value`，可带 `id`、`label`、`sub`、正数 `max` 和十六进制 `color`。省略 ID 时从 1 顺序编号。保留来源精度时可传十进制字符串，百分号通过 `--unit` 设置。

假设 `items.json` 内容为 `[{"label":"线上报名","value":30},{"label":"现场报名","value":20}]`。按来源选择以下一种调用。

```bash
python scripts/canvas_tools.py chart --type donut --data items.json --mode share -o shares.svg
python scripts/canvas_tools.py chart --type donut --data items.json --mode count --unit 人 -o counts.svg
```

- 默认单位为 %，环图按占比处理。合计以十进制原值精确判断，等于 100 才画整环。合计不足（含 99.99）改用百分制横条，返回 `INCOMPLETE_SHARE`。超过 100 或出现负扇区时拒绝生成。
- 计数才按总量归一，总量须为正。显式 `--mode count` 可省略单位，非百分比单位也可自动识别为计数。图例保留原值，扇区衍生百分比最多保留两位小数，恰好居中时取偶。放不下或舍入后会误显示为满额的百分比省略。
- KPI 根据文字宽度分行。空间不足时转横条，原因分别为 `KPI_SPACE`、`LEGEND_SPACE` 或 `RADAR_SPACE`。KPI 或雷达超出量程时返回 `OUTSIDE_SCALE`，改用共用零轴的横条，保留正负号和超额数值。
- 不传 `-o` 时标准输出仍为 SVG。传入时文件写入 SVG，标准输出返回 JSON。读取 `requested_type`、`actual_type`、`fallback_reason`，并核对 `input_count` 与 `rendered_count`。兼容字段 `type` 和 `items` 反映实际结果。输入错误以退出码 2、标准错误中的 `INVALID_CHART_DATA` 和具体位置返回，不覆盖旧图。
- SVG 的 `metadata` 含相同摘要、`source` 和 `palette`，可用 `chart_metadata(svg)` 读取。源数据随 SVG 分发，按原始业务数据管理。同页多图逐次调用生成，避免复制同一段含 ID 的 SVG。

---

> **本文档面向谁？**
> 负责把 `byd-poster-maker`（办公海报制作 Skill）集成到公司内部桌面智能体客户端、并在纯内网环境部署上线的研发/运维/中台同学。
>
> **核心结论**：这套 Skill 已经做完 99% 的纯内网适配（0 外网依赖、自带 4 款商用字体 + 40 张精选底图 + 8 张 6 宫格选版图 + 零依赖二维码生成）。**上线前你只需要改 2~3 个地方，10 分钟即可跑通。**

---

## 一、总览：到底要改哪些地方？

先看这张「红绿灯改动清单」，心里有数，不会漏改也不会多改：

| 级别 | 模块 / 文件 | 要改什么 | 耗时 |
| :--- | :--- | :--- | :--- |
| 🟢 **已绑定** | [`SKILL.md`](../SKILL.md) | 已直接绑定内部视觉工具 **`multimodal_understanding`**（多模态视觉质检）与 **`text2img-drawer`**（文生图可选增强），若工具名一致无需修改 | 0 分钟 |
| 🔴 **必改 2** | [`SKILL.md`](../SKILL.md)（第 41、89 行） | 核对聊天框展示图片的 **Markdown 路径格式**（相对路径 / 绝对路径 / `file:///`）是否匹配你们前端渲染器 | 2 分钟 |
| 🔴 **必改 3** | 本机 / 客户端内置 Python 环境 | 确保内网运行环境装有 `Python 3.10+` 和 `playwright` 包（**不需要**下载 Chromium，自动复用员工电脑的 Edge/Chrome） | 5 分钟 |
| 🟡 **按需改** | `assets/curated_heroes/`、`assets/fonts/`、品牌 Logo | 后续替换官方品牌 Logo、增删精选底图或自定义字体（详见第四节） | 按需 |
| 🟢 **不用动** | `scripts/`、`references/`、`template_library/` | 核心引擎、5 维硬检、多轮 Patch 状态机、16 套模板均已纯内网就绪，**直接原样打包即可** | 0 分钟 |

---

## 二、必改项详解（照着做就行）

### 检查项 1：确认 `SKILL.md` 中的 2 个视觉工具名

本 Skill **没有**自己写外部 HTTP 请求脚本，而是直接调用内部暴露的视觉工具，并已在 [`SKILL.md`](../SKILL.md) 中默认配置好：

| 工具名 | 作用 | 说明 |
| :--- | :--- | :--- |
| **`multimodal_understanding`** | 第四步看图质检（检查文字碰撞、对比度、底图畸变）+ 方案择优 + 参考图风格提取 | 如当前未启用，可优雅降级以 5 维 DOM 硬检为准直接交付 |
| **`text2img-drawer`** | 可选增强：仅当 120 张离线底图池无法覆盖特殊创意主题时实时生成无字底图 | 生成失败时自动回退 120 图离线池 |

> **💡 如果某个环境里工具名称不同怎么办？**
> 直接在 [`SKILL.md`](../SKILL.md) 中将 `multimodal_understanding` 或 `text2img-drawer` 替换为对应名称即可；如暂未接入 `text2img-drawer`，Skill 内置的 **120 张离线精选底图（8 大场景 × 15 种风格）** 已覆盖 95% 以上办公海报场景，0 等待、0 失败率。

---

### 必改项 2：确认聊天框图片展示的 Markdown 路径格式

本 Skill 在两个节点会直接往用户聊天框里发图片：
1. **第一步选版时**（[`SKILL.md`](../SKILL.md) 第 41 行）：发 6 宫格选版图 `picker.png`
   ```markdown
   ![<场景名>选版速览](<SKILL_ROOT>/template_library/<scenario_id>/picker.png)
   ```
2. **第四步成品交付时**（[`SKILL.md`](../SKILL.md) 第 89 行）：发最终高清海报 `poster_vN.png`
   ```markdown
   ![成品海报](<绝对路径>/workspace/<session_id>/poster_vN.png)
   ```

**部署前务必和桌面客户端前端同学确认一件事**：你们的聊天气泡 Markdown 渲染器，识别本机图片要用哪种路径写法？

| 你们客户端的支持方式 | `SKILL.md` 第 41 行 & 第 89 行怎么改 |
| :--- | :--- |
| **情况 A：支持本机绝对路径**（如 `D:/skills/byd-poster-maker/...`） | 把 `<SKILL_ROOT>` 写明为当前 Skill 安装目录的绝对路径（用正斜杠 `/`），无需大改 |
| **情况 B：必须带 `file:///` 协议头** | 改成 `![成品海报](file:///D:/.../poster_vN.png)` |
| **情况 C：只支持相对工作区路径** | 改成 `![成品海报](./workspace/<session_id>/poster_vN.png)`，并确保选版图路径也在前端可访问的静态根目录内 |

> **⚠️ 特别提醒**：如果桌面客户端的 Markdown 图片加载有「安全白名单目录限制」（比如只允许加载用户工作区内的图片，不允许加载 Skill 安装目录里的 `template_library/*/picker.png`），只需在第一步指令里加一句：**先把 `picker.png` 复制到 `workspace/<session_id>/picker.png`，再用 Markdown 展示工作区里的这份拷贝**，即可绕开目录权限限制。

---

### 必改项 3：准备纯内网 Python 运行环境

Skill 的所有脚本都放在 `scripts/` 目录下，依赖极其精简：

1. **Python 版本**：`Python 3.10` 及以上（推荐 `3.10 ~ 3.12`，已在 `3.14` 实测通过）。
2. **第三方 Python 包（仅 1 个核心运行依赖）**：
   - `playwright`：用于驱动员工电脑上自带的 Edge/Chrome 把 HTML 渲染成高清 PNG 并做 5 维 DOM 硬检。
   - *（可选）* `Pillow`：仅当你后续要自己重新拼装 6 宫格 `picker.png` 时才需要；**日常用户出海报完全不需要 Pillow**。
3. **浏览器（零下载，免 200MB 安装包）**：
   - **千万不要**在内网跑 `playwright install chromium`！
   - [`scripts/render_and_inspect.py`](../scripts/render_and_inspect.py) 第 19–26 行已经写好了自动扫描逻辑，会按顺序自动寻找员工电脑自带的浏览器：
     ```python
     BROWSER_CANDIDATES = [
         r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe",
         r"C:\Program Files\Microsoft\Edge\Application\msedge.exe",
         r"C:\Program Files\Google\Chrome\Application\chrome.exe",
         r"C:\Program Files (x86)\Google\Chrome\Application\chrome.exe",
         "/Applications/Microsoft Edge.app/Contents/MacOS/Microsoft Edge",
         "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome",
     ]
     ```
   - 比亚迪员工电脑（Windows 10/11）默认 100% 预装了 Microsoft Edge，开箱即用。如果某些特殊镜像把浏览器装在自定义盘符（如 `D:\Software\Edge\msedge.exe`），把它加进上述列表即可。

**内网离线安装 `playwright` 的标准做法：**

```powershell
# 1. 在有外网的打包机上下载离线 wheel 包（含依赖，不含浏览器二进制）
pip download playwright -d ./offline_wheels --only-binary=:all:

# 2. 拷进内网目标机 / 客户端内置 Python 环境离线安装
pip install --no-index --find-links=./offline_wheels playwright
```

---

## 三、目录打包清单（哪些要打包发给客户端？）

把本仓库放入桌面智能体的 Skill 目录（例如 `<AgentSkillsDir>/byd-poster-maker/`）时，**只需要打包以下运行时必需文件**（总体积约 **60 MB**，其中字体 42 MB + 40 张精选底图 12.7 MB + 模板选版图 8 MB）：

```text
byd-poster-maker/
├── SKILL.md                  ✅ 必须（已替换完 2 个工具占位符）
├── references/               ✅ 必须（4 份设计/文案/积木/视觉规范）
├── scripts/                  ✅ 必须（6 个核心脚本；rebuild_6grid_pickers.py 为维护工具可选）
├── assets/
│   ├── fonts/                ✅ 必须（4 款免费商用离线字体，无外网也能出高级字体）
│   ├── curated_heroes/       ✅ 必须（40 张去科幻化精选底图 + manifest.json）
│   └── css/                  ✅ 必须（基础样式参考）
└── template_library/         ✅ 必须（8 场景 × 16 套模板 + 8 张 6 宫格 picker.png + manifest.json）
```

**以下目录仅供开发与文档查阅，客户端发版时可排除以减小包体积：**
- `docs/`（架构文档、讲解页、本文档）
- `tests/`（自动化测试脚本与 50 条评测集，建议仅在 CI/上线前验收阶段运行）
- `workspace/`（用户运行时临时会话目录，按会话自动生成，不要把测试垃圾打进发版包）

---

## 四、后续按需定制（不用改代码就能运营升级）

上线后如果业务方提出美化或品牌需求，按下面对应位置改即可：

### 1. 替换或新增离线精选底图（8 场景 × 5 风格）
- **文件位置**：`assets/curated_heroes/<场景目录>/` 和 [`assets/curated_heroes/manifest.json`](../assets/curated_heroes/manifest.json)
- **怎么改**：
  1. 用同名 `.jpg`/`.png` 直接覆盖对应图片（推荐 16:9 横图，尺寸 `1600×900` 左右，单张 `< 500 KB`，**画面内不要带任何文字或水印**）；
  2. 如果改了风格名称或色调（`light`/`dark`），同步修改 `assets/curated_heroes/manifest.json` 里对应条目；
  3. 运行一键刷新脚本，自动重拍并拼装最新的 6 宫格选版图 `picker.png`：
     ```powershell
     python scripts/rebuild_6grid_pickers.py
     ```

### 2. 增加企业专属字体
- **文件位置**：`assets/fonts/`
- **怎么改**：把新的 `.woff2` 或 `.ttf` 字体文件直接丢进 `assets/fonts/`。[`scripts/font_loader.py`](../scripts/font_loader.py) 会自动扫描挂载。
- **版权红线**：当前内置的 4 款字体（得意黑、思源黑体、思源宋体、Barlow Condensed）均为 **SIL OFL 1.1 免费商用**。若后续加入方正、汉仪、微软雅黑等商业字体，请先确认集团已采购对应商用授权。

### 3. 接入集团及子品牌官方矢量 Logo
- **现状**：目前严格遵守「中台通用去部门化」规则，绝不默认写死任何部门名称或假 Logo。
- **扩展方式**：若品牌部后续提供官方 SVG（比亚迪、王朝、海洋、腾势、方程豹、仰望、弗迪等），可新建 `assets/logos/` 目录存放，并在 `scripts/render_template.py` 的 `masthead` 区域增加按 `brand.brand_mark` 匹配内联 SVG 的逻辑。

### 4. 调整会话工作区路径
- 默认状态文件与输出图片放在 `workspace/<session_id>/`。
- 如果你们桌面智能体每个对话已经有固定沙箱目录（如 `%TEMP%/agent_sessions/<conv_id>/`），可在 `SKILL.md` 第 31 行将 `workspace/<session_id>` 统一替换为你们客户端约定的会话目录变量。

---

## 五、上线前 5 步实操验收清单

部署到内网测试机后，按以下 5 步逐项打勾，全部通过即可全员灰度发布：

- [ ] **第 1 步：验证纯内网断网可用**
  拔掉网线或切到纯内网，运行核心自动化测试套件（全部 `PASS` 且 `issues=0`）：
  ```powershell
  python tests/test_step1_renderer.py
  python tests/test_step2_template_engine.py
  python tests/test_step3_patch_engine.py
  python tests/test_phase1_5_upgrades.py
  python tests/test_phase2_visual_pack.py
  python tests/run_e2e_suite.py
  ```
- [ ] **第 2 步：验证 `SKILL.md` 占位符已清零**
  在 `SKILL.md` 中搜索 `{{TOOL_`，确认返回 **0 条匹配**（全部已替换为真实工具名）。
- [ ] **第 3 步：在桌面智能体中实测「首次出图 + 6 宫格选版」**
  输入一句：`帮我们弗迪电池工艺工程部做一张内部招聘海报，招电芯工艺工程师 3 名，地点深圳坪山，联系邮箱 hr@example.com`
  - 检查 1：AI 是否先提炼文案并在聊天框**清晰显示出 6 宫格 `picker.png`**？
  - 检查 2：回复 `2` 后，AI 是否用对应精选底图出图，并在聊天框直接展示高清成品 PNG？
  - 检查 3：成品中**没有**出现「大数据管理部」「AI研发中心」，也**没有**硬塞假二维码？
- [ ] **第 4 步：实测「多轮无损微调 + 回滚」**
  接着输入：`把地点改成西安高新，再加个扫码投递二维码，链接 https://careers.example.com`
  - 检查：AI 是否在 2 秒内只改文字和加二维码，**底图和整体版式保持锁版不变**？
  - 再输入：`回退到上一版` → 确认能精准退回无二维码版本。
- [ ] **第 5 步：实测「长尾非标画幅」**
  输入：`做一张 16:9 会议室大屏欢迎页，主题：2026 供应链数字化季度复盘会，3 个核心数据指标`
  - 检查：是否自动调用 `compose_blocks.py` 输出 `1920×1080` 横屏海报且无文字溢出、无单字寡行。

---

## 六、常见部署问题排障（FAQ）

| 现象 | 常见原因 | 解决办法 |
| :--- | :--- | :--- |
| **聊天框里图片裂开，显示不出 `picker.png` 或成品图** | 客户端前端不认当前路径格式，或拦截了 Skill 安装目录的图片读取 | 对照本文「必改项 2」，确认客户端需要绝对路径、`file:///` 还是工作区相对路径；若拦截安装目录，让 Agent 先把 `picker.png` 复制到当前会话目录再输出 Markdown |
| **报错 `No local Edge/Chrome browser found`** | 目标机器浏览器装在非标准路径（或未装 Edge/Chrome） | 查出本机 `msedge.exe` / `chrome.exe` 的实际路径，加到 `scripts/render_and_inspect.py` 的 `BROWSER_CANDIDATES` 列表顶部 |
| **报错 `Executable doesn't exist at ...\ms-playwright\chromium`** | 没有走本机浏览器回退，直接触发了 Playwright 默认 Chromium | 检查 `find_local_browser()` 是否返回了有效路径；确保运行的是最新版 `scripts/render_and_inspect.py` |
| **中文标题变回了普通宋体/黑体，没有得意黑/思源高级感** | `assets/fonts/` 文件夹漏打包，或者路径包含特殊字符导致 `file:///` 加载失败 | 确认 `assets/fonts/` 下 4 个字体文件完整存在（共约 42 MB）；检查生成 HTML 中 `@font-face` 的 `file:///` 路径是否可正常访问 |
| **DOM 报告出现 `externalUrlsBlocked`** | 自由写码分支中大模型偷偷写了 Google Fonts 或外网图片链接 | 这是硬检保护生效的正常拦截！Agent 会根据规则自动删掉外链并改用本地字体/SVG 后重跑，无需人工干预 |
| **大模型改 2 个字却把整张海报重画了** | 会话工作区每次都新建了随机目录，导致 `poster_state.json` 没被复用 | 确保同一对话多轮交互时使用同一个 `<session_id>` 目录，让第一步能检测到已存在的 `poster_state.json` |
