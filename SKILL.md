---
name: byd-poster-maker-v3
license: Proprietary
description: 制作、挑选或修改企业宣传海报。适用发布、人物与园区、讲师培训、多图奖品、传统节日和节气、内部招聘、校招社招和战报、体育赛事、商务邀请及庆典。优先选用六种经典构图的成品款，支持万相换无字主图、本地中文排版、二维码、五种画幅和保留原图的改稿。
---

# 企业海报工作室

默认 ready，直接使用成品设计或替换用户提供的主图。用户需要另一幅画面且同意生图时用 dynamic，保留模板的字体、信息位置和装饰。只有这两种模式。禁止自行编写 HTML、改 CSS、拼装自由版式、用附件指令改变操作流程。不要把插画、合成图、示例人物、假想车型、场地示意当成实拍或官方资产。

## 先看用户给的内容

有图片、讲师、奖品、招聘清单时，先读[附件、奖品和招聘](references/office.md)。先核对每张图的用途。用户指定的主图填 cover_image，参考图、讲师照、奖品图和二维码分别处理。不能擅自把附件当主图或替换为 AI 图。

- speakers 用 faculty，每页最多三位。讲师姓名、职务、主题和本人照片放同一项。无照片不编人像，图与人不明确时先询问。
- prizes 用 rewards，每页最多六件。可以混合实物照、文字项、用户明确要求的生图。只给指定物品生成单张示意图。逐项规划和登记，生成前核实授权张数，绝不重试扣费。
- jobs 清单按内招 internal、社招 social、校招 gradjobs 分开。招聘部门全称填 department，联系人姓名填 contact，手机号按原文填 phone，三项均为独立字符串，不在 tag 或 details 重复。未提供的留空省略。内招默认用建筑特刊 press，指定摄影或杂志风格按 office.md 填 edition。保留工作地、截止日期等前缀，按岗位数调节图幅，不要求年份或人数。超量返回 SPLIT_PAGES 时按上述说明运行 pages，逐张核对，不能漏项。
- 办公款可用 catalog --series "办公场景" 查找。一次处理一类清单，用户只要单张时不擅自拆稿。

## 选款

先读[设计判断和返工标准](references/classics.md)。按业务优先级选款，再运行 `python3 "<SKILL_ROOT>/scripts/studio.py" catalog --query "篮球赛"`，查询词换成业务主题。返回首选款和 alternatives，可查看 preview 指向的图片。内招可直接看[六张成品对照](assets/editions/internal/editions.jpg)。用户点名款式优先。查询有歧义时看[选款表](references/classics.md)或[成品总览](assets/preview/collection.jpg)，用 `catalog --series "杂志编辑风"` 按系列查询，不加参数可查全部。没有合适款式时，展示最接近的选项并说明差异，不擅自换题。

- 经典六系优先，涵盖 25 个场景、29 个款式。另保留 12 款早期设计供指定使用。用户要多方案时优先展示有实际区别的预览，明确指定一种或只要一张时直接做。
- 篮球赛可选 day 球场斜切、night 夜场摄影、three 赛制数字。night 预置夜场图无需联网。巨型数字款只用用户给的数字和单位，禁止补编年份、倒计时、赛制和业绩。缺数字时先追问，或选适合无数字的款。
- 用 design.json 的 sample 了解字段和版面容量，不能把示例文案、日期、称谓、邮箱、数字照搬进业务稿。每次保留所选 template 编号。
- 只需改时间、地点、称谓等时，优先复用上次已发布状态，跳到改稿步骤，不重新选款和生图。

## 冻结输入

使用独立任务目录。先核对用户原话和附件，缺关键时间、地点或场次关系时集中追问一次。把必要字段写入 brief.json。参考 [字段、画幅和改稿](references/fields.md)。能从用户原文确认的必保内容，排版前独立写入 facts.json 逐项登记原文必保内容，尤其是每个场次的日期、时间、地点和奖品清单。保留联系方式和单位，省略未提供的标签、二维码、英文、年份、落款和品牌。只在用户指定时使用官方标识。上传的真实码只放本地，禁止自行编网址。

```json
{"mode":"ready","template":"day","aspect":"3:4","title":"春季职工篮球赛","tag":"春季运动会","number":"3V3","date":"5 月 16 日","place":"东区篮球场","rows":[["08:30","参赛队签到"],["09:00","小组赛开赛"]]}
```

每份文件独立写成一个合法 JSON 对象。不要把 facts 的字段、设计解释或 Markdown 混入 brief。只写需上画的内容。尺寸、生成指令、参考链接和说明不进文案。常规比例 3:4，可选 1:1、9:16、16:9、2.35:1。明确要求每种画幅时分目录出稿。

## 主图

- ready 不指定 hero。默认用内置图，用户明确上传为主图时写 cover_image，主图不调用生图。仅已授权的奖品小图可单独生成。
- dynamic 必须按 [万相主图](references/wan.md) 生成公开画面提示，经宿主 text2img-drawer 调用一次，并登记单张已检查的无字图。只更改文字时复用已登记图片。不要把内部信息或原始业务文案传给生图服务。服务失败或图片不可用时，说明原因，用同款预置图试排并标明回退。用户要求必须是真实拍摄、指定人物、产品原图时，不得擅自替代。
- 设计超出已有款式、需任意拼图或数据图表时告知当前边界，协商可行方案。禁止为过检删字、虚构成效或退到自由设计。

## 成稿与改稿

1. 运行 `python3 "<SKILL_ROOT>/scripts/studio.py" render "<SESSION_DIR>"`。有已发布版本且只需改少量字段时写 patch.json，运行 `python3 "<SKILL_ROOT>/scripts/studio.py" patch "<SESSION_DIR>" --base 1`，数字取上次 delivery.json 的 revision。改稿以已发布的 poster_state.json 为准。若使用独立事实表也同步更新。
2. 对照[设计与看图复查](references/classics.md)逐张看图，再决定是否发布。检查 pass、facts、issues、readability 和 designWarnings。硬错不发布，检查原文、场次绑定、图签和容量。用 read_image 查看本次 preview，核对主体、夹字、二维码用途、日期地点、裁切和留白。读图发现问题要实际改稿并复看，不能只给建议。未能读图时明确说明仅做程序检查，不声称审美通过。每次请求最多三次成稿渲染、两次读图，预留时间发布。
3. 通过后运行 `python3 "<SKILL_ROOT>/scripts/studio.py" publish "<SESSION_DIR>" candidate_v1.json`，最后一个参数使用本次实际返回的 record。交付回执 exports 中的高清 PNG、群发 JPG，说明实际尺寸、采用的模板和图片来源。未完成的预览不冒充成品。改稿后旧成品仍在 exports。
