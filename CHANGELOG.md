# 海报制作 Skill 版本记录

## v5.3 · 去死板弹性构图、时间轴容器内聚、人像空间留白亲和与首版看图审稿

2026-12-22 · 基于 `v5.2`（`ecf6b97`）真实对话跑图复盘收口，保持独立安装目录 `byd-poster-maker-v5`。

- **解除硬编码时间轴竖线，彻底杜绝线条穿字**：将 `timeline_spine_list` 的纵向连接线从画布死坐标 `top:455px` 解耦，改为内聚绑定于 `.block-timeline` 卡片列表容器内部（严格首尾圆点相连），物理杜绝竖线刺穿上方副标题或悬空越界。
- **人像空间留白亲和与无大纲通铺留白（不写一刀切死规则）**：`search-heroes` 新增 `--has-portrait` 柔和空间加权（优先推荐暖光书院/柔焦光影底图，温和降低右侧密集工程线框权重）并在 `S2` 讲师圆拱窗背后注入柔和呼吸光晕衬底；当输入为轻量信息（仅标题+嘉宾+时间地点，`block_type: "none"`）时，`S2` 自动取消底部空灰盘并通铺底图舒展落位。
- **极简信息「一事实只放一处」与首版 `read_image` 看图审稿**：在 `SKILL.md` 与 `spec-schema.md` 并列给出「有大纲卡片 vs 无大纲留白」双范式，明确同一事实绝不跨槽位重复抄写，并要求启用 `read_image` 时首版必看 1 次成图（查穿字打架、跨区重复与对比度，最多 1 次自修防死循环）。
- [安装包](dist/byd-poster-maker-v5.3.zip) · [SHA-256](dist/byd-poster-maker-v5.3.zip.sha256) · [部署与回退](docs/DEPLOYMENT_GUIDE.md)

---

## v5.2 · 业务信息零遗漏、像素级对比度自愈、S3 通透分栏与多层意图路由

2026-12-22 · 基于 `v5.1`（`aa28491`）及独立深度评测全量加固，保持独立安装目录 `byd-poster-maker-v5`。

- **业务事实完整性契约与零虚构保障**：彻底消除 `timeline_spine_list` 未传时间时自动编造 `09:00/10:00` 的隐患；补齐 `S1/S3/S4` 及 `4:3`/`16:9` 横版切换时的讲师照片/姓名/职称、`mega_stat`、`cross_banner` 与无列表独立 `chart_kpi_combo` 渲染；取消全部 7 类组件的列表静默截断（`[:5]`/`[:4]` 等），超量内容自动触发 `.auto-long` 无缝延展；编译期注入 `#poster-fact-contract`，由浏览器裁判逐项核对事实文本、嘉宾人像、二维码与 SVG 图表可见性。
- **异常输入拦截与零值图表修正**：传入不存在的二维码图片路径（如 `missing_signup.png`）时显式抛错拦截，严禁把文件名编码为假二维码；无效 `backdrop.hero_id` 自动按上下文语义检索回退；修正 `bar`/`kpi`/`radar` 图表对 `0` 值仍绘制正长度条形/弧线的缺陷，并支持 `>4` 项 KPI 多行排布。
- **真实像素对比度自愈与 `S3` 分栏通透化**：`render_referee.py` 在隐藏前景字后对主标题背后真实渲染像素抽样计算 WCAG 对比度，低于 `3.8:1`（如深红醒狮底图误配浅色色板）时自动在内存翻转字色/注入局部阅读衬底自愈至 `≥7.0:1`；`S3_editorial_siderail` 废除 `92%` 全屏白雾遮罩改为局部角落阅读光晕，侧栏 `≤3` 张卡片自动改单列舒展排布，并支持右置主体横图自动切换为左轨右景与主体焦点对齐。
- **多层业务意图检索**：增加数字单位词界保护（杜绝“软件开发招聘 1024 名额”误命中程序员节）；扩充节日期间安全生产/数据保密红线主意图优先回退 `07_security_compliance`；新增“清明”等肃穆节气自动路由至青黛/水墨素雅底图。
- [安装包](dist/byd-poster-maker-v5.2.zip) · [SHA-256](dist/byd-poster-maker-v5.2.zip.sha256) · [部署与回退](docs/DEPLOYMENT_GUIDE.md)

---

## v5.1 · 节日排版美学收口、去重轻压与全链路加固

2026-12-22 · 基于 `v5.0`（`aab7a1b`）深度复盘收口，保持独立安装目录 `byd-poster-maker-v5`。

- **根治 4 项节日与跨画幅排版大问题**：`S1` 文字框自动钳位避让顶栏机构名与底栏落款（消除 18/55 节日图 `TEXT_COLLISION`）；新增 `14_festive_vermilion`（宣纸朱砂）色板并按节庆/载体自动映射情绪色板与宋明异质字体（消除省略 `mood` 时落入科技冰蓝 `#165DFF` 与主副标同死黑 `#000000`）；跨画幅采用同色长卷靠边停靠与边缘透明羽化（彻底移除 `filter:blur(40px)` 硬切毛玻璃边）；`vertical_rl` 东方竖排自动感知右置梅枝/花灯镜像至左留白，`S2` 底部主景图自动底对齐防半腰截断。
- **检索安全回退与节气路由**：节前安全合规警示与事故通报自动回退至 `07_security_compliance` 严肃底图池（零喜庆错配、零空结果）；重阳/冬至/七夕等传统节气自动匹配温润东方/社交插画并隔离冷硬工程线描；提拔 24 张优质 `rebuild_*` 代表作进入 `featured` 权重池。
- **264 张感知哈希去重、轻压瘦身与双墙更新**：剔除合并 4 组 `dHash=0` 重复编码图（保留兼容别名映射）并对超大图高保真轻压，安装包从 `96.04 MB` 压降至 `~81 MB` 安全区；重绘匹配 `v5.1` 四大骨架与 14 套色板的 `pickers` 选型双墙；打包脚本每次自动同步生成 `.sha256`。
- [安装包](dist/byd-poster-maker-v5.1.zip) · [SHA-256](dist/byd-poster-maker-v5.1.zip.sha256) · [部署与回退](docs/DEPLOYMENT_GUIDE.md)

---

## v5.0 · 扩充企业与节日底图

2026-12-22 · 基于 `exp/v4-architect` 的 `d0c55db`。使用独立目录 `byd-poster-maker-v5` 和 `poster_cli.py`。此前的模板命令和历史会话请使用原版本。

- 8 个办公场景各增加 10 张。新增 11 个节日与文化主题各 5 张。两份清单同步至 268 张。
- 主题别名与横竖版选择进入检索。新增底图的短标题可自动定位到文字区，兼顾主体保护和深浅配色。
- 更新场景速览墙，加入整库解码、去重、几何检查、安装包独立渲染测试。
- [安装包](dist/byd-poster-maker-v5.0.zip) · [SHA-256](dist/byd-poster-maker-v5.0.zip.sha256) · [部署与回退](docs/DEPLOYMENT_GUIDE.md)

---

## v4.0.0-rc.3 · 保留排版换图与场景成品

2026-12-21 · 内部试用候选。基于 `v4.0.0-rc.2`（`3502d44`），包含 `64474a2` 的场景设计、`bfcc96a` 的员工流程修复，以及本版的离线选图和多轮换图。

- 员工可说“排版不动，换成同事讨论”“给几张看看”“用第二张”或“恢复原图”。沿用六系成品和内招六款，支持五种画幅、上传照片、独立二维码、清单分页、授权动态主图和局部改字。
- 46 个模板编号细分 52 组图文搭配，登记 363 个备选组合，每组 5 至 10 张。新增 19 幅无字插画。内置图在本地按题材、近义词、排除词和裁切估计筛选。只换图时沿用已发布的文案和附件，找不到指定题材会保留原稿。
- 修复内招标题过大、长部门分行、岗位归属、讲师照片错配风险和分页遗漏。补充单人讲堂背景、对照图链接、室内球馆选图、重复日期及改稿事实表检查。只换图不能覆盖上传主图、生成主图或独立人物和奖品照片。
- [成品对照和测试边界](https://github.com/bankshotbandwidth/AI-training/blob/v4.0.0-rc.3/docs/ART_LIBRARY.md)。本轮真实 1017 走了内招、培训、篮球三组模拟对话，本地 Codex 复看。最终核验 10 份成稿、20 个文件。另做 415 次竖版和 204 次跨画幅离线试排。此前 15 题选款实测、12 题员工实测另计。安全预检、归档复查和干净解压测试通过。
- [接入说明](https://github.com/bankshotbandwidth/AI-training/blob/v4.0.0-rc.3/docs/DEPLOYMENT_GUIDE.md)。隔离安装，沿用目录 `byd-poster-maker-v3/`。新会话用 studio，保留旧 CLI。旧会话留在匹配版本。单人讲堂限符合条件的 3:4 海报，候选范围随版式与附件变化。尚未完成企业宿主、SkillHub 或新付费生图验收。需要回退时恢复 `v4.0.0-rc.2` 和相应宿主并保留原回执。

**安装附件**　`byd-poster-maker-v4-candidate.zip`，90,068,514 字节，352 项。

**SHA-256**　`8d891641301698e6801efa89f9c118c1b74dc5c8d146c1b8af7f1c2ed24231bf`

## 版本索引

| 版本与说明 | 定位 | 归档依据 |
|---|---|---|
| [v4.0.0-rc.3](https://github.com/bankshotbandwidth/AI-training/releases/tag/v4.0.0-rc.3) | 六系成品与离线换图候选 | [附注标签对应提交](https://github.com/bankshotbandwidth/AI-training/tree/v4.0.0-rc.3) |
| [v4.0.0-rc.2](https://github.com/bankshotbandwidth/AI-training/releases/tag/v4.0.0-rc.2) | 第九轮候选 | V4 · 第九轮受控排版与具名交付 · [`9c10955`](https://github.com/bankshotbandwidth/AI-training/commit/9c109553962059b2b159283e275048c2d69e767c) |
| [v4.0.0-rc.1](https://github.com/bankshotbandwidth/AI-training/releases/tag/v4.0.0-rc.1) | 历史候选 | V4 · 第八轮 8C 安全修订 · [`05c5dad`](https://github.com/bankshotbandwidth/AI-training/commit/05c5dada2631ccd19dca0689e6a54a25f11aac8d) |
| [v3.0.0](https://github.com/bankshotbandwidth/AI-training/releases/tag/v3.0.0) | 历史存档 | V3 · 离线图表与程序化背景 · [`f79ce32`](https://github.com/bankshotbandwidth/AI-training/commit/f79ce32b2ffabebe814691819f12f9bed5c4dcb0) |
| [v2.0.0](https://github.com/bankshotbandwidth/AI-training/releases/tag/v2.0.0) | 历史存档 | V2 · 自由画布与双墙选型 · [`126b57a`](https://github.com/bankshotbandwidth/AI-training/commit/126b57a2ca5b25c9ca6fd7769fdb36d05deab241) |
| [v1.0.0](https://github.com/bankshotbandwidth/AI-training/releases/tag/v1.0.0) | 历史存档，无独立附件 | V1 · 模板、模块与多方案选版 · [`224f6a0`](https://github.com/bankshotbandwidth/AI-training/commit/224f6a0e2aba6dc58059ec0952688b3a8610d99c) |

迁移前 GitHub 没有发布标签。V1、V2、V3 和 V4 8C 使用各分支清理示例后的末版提交回填，保留原提交时间。第九轮的标签指向合入主线并附带版本说明的提交。历史编号为本次补录，GitHub 发布日期为补录日。研发测试、同版本重打包与中间修订归入相应版本，未另建发布。

## v4.0.0-rc.2 · V4 · 第九轮受控排版与具名交付

**第九轮候选** · [查看源代码](https://github.com/bankshotbandwidth/AI-training/tree/v4.0.0-rc.2) · [版本索引](https://github.com/bankshotbandwidth/AI-training/blob/v4.0.0-rc.2/CHANGELOG.md)

- 运行时基线 `9c10955`。普通单稿提交业务字段，兼容的 05 议程和 07 招聘填固定范本，其他常规任务用模块组合。特殊构图保留自由画布。
- 本地发布回执增加 `exports`。正式文件按主题、任务短码、版本及高清版或群发版命名，逐项核对摘要。上传端须按回执取件。
- 本轮建立 main、附注标签和 GitHub Release 发布流程。安装包与第九轮提交逐字节相同。安全预检、9 项安全回归、原包逐文件核对和干净解压测试通过。
- 预填字段 12 题及离线宿主回放 7 题与真实模型测试分开统计。后续 1017 研发宿主 6 题首稿均通过并本地模拟登记，4 题有设计提醒。未调用万相，未完成生产验收。
- 与 V3 共用安装名。只在隔离工作区试用，需确认工具权限、图片裁切、小字和外部登记。回退到 `v4.0.0-rc.1` 时同步恢复匹配宿主，保留原回执。

**安装附件**　`byd-poster-maker-v4-candidate.zip`，目录 `byd-poster-maker-v3/`，189 个文件，56,914,038 字节。

按本版本白名单核对原包内容并通过干净解压测试。

SHA-256　`ba6c17f781776740930e513a0fa4a1cc72c0462d86498f01556f6c7808896630`

## v4.0.0-rc.1 · V4 · 第八轮 8C 安全修订

**历史候选** · [查看源代码](https://github.com/bankshotbandwidth/AI-training/tree/v4.0.0-rc.1) · [版本索引](https://github.com/bankshotbandwidth/AI-training/blob/main/CHANGELOG.md)

- 收录第七轮 7C 的事实校验、交付保护与 1017 研发评测基线，第八轮 8B 的选图、配色、构图反馈，以及 8C 的活动类型、无依据物资承诺和空网格检查。
- 8C 初版 `58aff3c` 后，`c371601` 加固图片读取。后续增加打包前安全检查、独立白名单和单 ZIP 分发。这个标签对应修订后的 188 文件版本。
- 8B 同题 22 次均完成研发环境登记，独立自动复核 21 次未见缺项。8C 以离线回放为依据，不能沿用 8B 的模型结论。与 V3 共用目录，仅供隔离试用。生产环境及平台复扫仍需另验。

**安装附件**　`byd-poster-maker-v4-candidate.zip`，目录 `byd-poster-maker-v3/`，188 个文件，56,904,605 字节。

按对应版本的白名单核对原包内容并通过干净解压测试。

SHA-256　`e9a4d9f2ce35d3586f005cc817f6d62fd689c5c4c20be0ae6bbaffef7bc43cef`

## v3.0.0 · V3 · 离线图表与程序化背景

**历史存档** · [查看源代码](https://github.com/bankshotbandwidth/AI-training/tree/v3.0.0) · [版本索引](https://github.com/bankshotbandwidth/AI-training/blob/main/CHANGELOG.md)

- 在 V2 基础上加入本地矢量图表和程序化背景生成，支持无需在线生图的素材制作。
- 运行时定版于 `f940741`。保留自由画布、素材准备和原型选版流程。此标签是迁移前 V3 的最终留档。
- V4 候选沿用此安装目录。试用 V4 前请备份并隔离安装。回退时恢复本标签的原包及匹配宿主配置。

**安装附件**　`byd-poster-maker-v3.zip`，目录 `byd-poster-maker-v3/`，187 个文件，56,790,782 字节。

归档原包保留当时的文本换行。CRC、现行内容扫描与忽略行尾差异的源文件比对通过，未重新执行历史宿主验收。

SHA-256　`c62779baa0860f24bb8cebd5e860548c7667acc16b262879ccd14ed95a771daa`

## v2.0.0 · V2 · 自由画布与双墙选型

**历史存档** · [查看源代码](https://github.com/bankshotbandwidth/AI-training/tree/v2.0.0) · [版本索引](https://github.com/bankshotbandwidth/AI-training/blob/main/CHANGELOG.md)

- 引入自由 HTML/CSS 画布和离线原子工具，保留原型选版。提供 12 种构图参考、12 套配色、图片处理与浏览器检查。
- 完善跨平台渲染、长文提炼、图片变形检查和渲染预算。末版移除优设标题黑，安装包定版于 `679d508`。
- 适合回看模型直接编排画布的流程。布局质量取决于宿主的设计和代码能力。与 V1 分目录安装，回退前保留工作区。

**安装附件**　`byd-poster-maker-v2.zip`，目录 `byd-poster-maker-v2/`，186 个文件，56,776,719 字节。

归档原包保留当时的文本换行。CRC、现行内容扫描与忽略行尾差异的源文件比对通过，未重新执行历史宿主验收。

SHA-256　`9b234fe260ec2d769197edc88cc552de385995982cc50a5d784e2500eaf0bbf0`

## v1.0.0 · V1 · 模板、模块与多方案选版

**历史存档，无独立附件** · [查看源代码](https://github.com/bankshotbandwidth/AI-training/tree/v1.0.0) · [版本索引](https://github.com/bankshotbandwidth/AI-training/blob/main/CHANGELOG.md)

- 建立离线范本、模块拼装和六种构图原型，支持多画幅、120 张图库、主题选版、用户图片、原始二维码及局部改稿。
- 末版强化浏览器渲染核对、早停保护和交付清单。历史安装包定版于 `48bbf61`，标签包含后续评测集与示例清理。
- 仅供追溯。原包入口为 14,374 字节，超过现行 7,500 字节限制。保留原始 Git 历史和摘要，本次不另发安装附件。请勿把 GitHub 自动源码包当作安装包。

**历史包记录**　`byd-poster-maker.zip`，目录 `byd-poster-maker/`，171 个文件，56,930,707 字节。

原始 ZIP 可读性及 CRC 已核对，仅存档。

SHA-256　`a86715edf88e167a32c8edc27e84329aff676ff21585775e9ec300182a5b07a7`

## 研发与安装包沿革

以下为原始提交索引。历史提交可能包含早期示例或已被后续检查替代的安装包，部署请以版本说明为准。

| 阶段 | 主要变更与原始提交 |
|---|---|
| V1 | [`51484d7`](https://github.com/bankshotbandwidth/AI-training/commit/51484d7b7a15ec7154ac2af04404491ab580970e) 首个分发包，[`700bfbd`](https://github.com/bankshotbandwidth/AI-training/commit/700bfbdf92c85011efe05d19bb8eb0ddf52a7eeb) 扫描修订，[`48bbf61`](https://github.com/bankshotbandwidth/AI-training/commit/48bbf61f111270eef657101a66e0bcb604e9c42a) 加固 DOM 校验及交付保护。 |
| V2 初期 | [`39fe9b0`](https://github.com/bankshotbandwidth/AI-training/commit/39fe9b0e907022befbca540ef0483c36df5985bb) 自由画布，[`2e64cfd`](https://github.com/bankshotbandwidth/AI-training/commit/2e64cfdb6a453f5996c20418c655a89e61c8282c) 跨平台保护，[`ac70849`](https://github.com/bankshotbandwidth/AI-training/commit/ac70849e44ff86108e5b215a58ee940b22a204e8) 长文提炼，[`f651baa`](https://github.com/bankshotbandwidth/AI-training/commit/f651baae9e68af66103e7378249f2734d28d161b) 文件读取修订。 |
| V2 选型 | [`2840beb`](https://github.com/bankshotbandwidth/AI-training/commit/2840beba966942f2ead10af441ea6ae151e23cdb) 双墙和人像工具，[`54153a2`](https://github.com/bankshotbandwidth/AI-training/commit/54153a2aa06826ccf9a72c98cf85229b76ff31bd) 画幅默认值，[`daaff90`](https://github.com/bankshotbandwidth/AI-training/commit/daaff900da01d603074e001329de77b2dc492c25) 选型确认，[`5bd2d51`](https://github.com/bankshotbandwidth/AI-training/commit/5bd2d514ce0868187f76950fd6415964182daefa) 渲染和读图预算，[`679d508`](https://github.com/bankshotbandwidth/AI-training/commit/679d508719a36d7b6ff87bc12b684a1210736550) 图片变形与字体修订。 |
| V3 | [`f940741`](https://github.com/bankshotbandwidth/AI-training/commit/f940741253d4ae1dc0da0c222cca64ab13e25306) 离线矢量图表和背景。 |
| V4 第 1–7 轮 | [`22385c9`](https://github.com/bankshotbandwidth/AI-training/commit/22385c9c63aba2a7e71c67a9c72f7f69152d8fcb) 评测入口，[`359931d`](https://github.com/bankshotbandwidth/AI-training/commit/359931d8b314bbeb6f3689c5c08c486efaa7053a) 方案，[`a38b097`](https://github.com/bankshotbandwidth/AI-training/commit/a38b0978c7c3c827ad36e48929deb528d92ebed2) 合入核验及第七轮 7C 基线。第 1–6 轮与试验分组见各轮报告，无独立发行记录。 |
| V4 第 8 轮 | 8A 为试验，[`cc64b10`](https://github.com/bankshotbandwidth/AI-training/commit/cc64b1085e5a3c8d1d5fe8ce4724736b7391f21f) 为 8B，[`58aff3c`](https://github.com/bankshotbandwidth/AI-training/commit/58aff3c1c4a1e731bc5686e2189e1bcfc6bd7073) 为 8C 首包，[`c371601`](https://github.com/bankshotbandwidth/AI-training/commit/c37160103fb2efad13402ddaa402d25829708782) 为安全修订，[`2a83639`](https://github.com/bankshotbandwidth/AI-training/commit/2a836393d30772fe7780e0da53945214d8485ec8) 和 [`86d1c92`](https://github.com/bankshotbandwidth/AI-training/commit/86d1c92336ba605fc2134237ad55a67c287902ae) 改善安检与单包管理。 |
| V4 第 9 轮 | [`9c10955`](https://github.com/bankshotbandwidth/AI-training/commit/9c109553962059b2b159283e275048c2d69e767c) 引入受控排版和具名交付，保留为优化前基线。 |

[第 1 轮](docs/V4_DS_ROUND1.md) · [第 2 轮](docs/V4_DS_ROUND2.md) · [第 3 轮](docs/V4_DS_ROUND3.md) · [第 4 轮](docs/V4_DS_ROUND4.md) · [第 5 轮](docs/V4_DS_ROUND5.md) · [第 6 轮](docs/V4_DS_ROUND6.md) · [第 7 轮](docs/V4_DS_ROUND7.md) · [第 8 轮](docs/V4_DS_ROUND8.md) · [第 9 轮](docs/V4_DS_ROUND9.md)
