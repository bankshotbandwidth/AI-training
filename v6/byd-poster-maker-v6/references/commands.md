# 工作目录和命令

需要 Python 3.9 至 3.12、requirements.txt 中的依赖、匹配的 Chromium 及系统中文字体。由宿主预装，安装时不读取私人资料。运行阶段离线。浏览器沙箱不可用时应由管理员排查。Windows 本地模式使用 pywin32 311。开始前按[桌面接入速查](desktop.md)运行 doctor。无命令行时使用同一套 Python 接口。

## 输入与入口

准备仅本次任务可写的工作目录。由宿主管理只读 job.json、assets 和 proof 目录，向模型开放受控命令。命令在技能目录执行，--work 指向任务目录。文件名直接放在工作目录，不接受跨目录路径。JSON 也可通过 --stdin 传递。

```json
{
  "id":"sample","revision":1,"mode":"demo","preserve_order":true,
  "canvas":{"width":1080,"height":1440,"scale":2},
  "facts":[
    {"id":"heading","text":"让想法落地"},
    {"id":"when","text":"6 月 18 日 14:00","group":"event"},
    {"id":"where","text":"研修楼一层","group":"event"}
  ],
  "assets":{},"slots":{}
}
```

width、height 是设计像素。长图可省略 height，由正常文档流决定内容高度。ratio 可用两个正整数，设置时按比例校验，并在作者 CSS 中匹配对应高度。scale 选 1、1.5、2 或 3，注意输出须为整数像素。工作目录和任务版本由宿主固定。

```sh
python -B scripts/poster.py inventory --work "$WORK"
python -B scripts/poster.py directory
python -B scripts/poster.py search --work "$WORK" --input query.json
python -B scripts/poster.py inspect --work "$WORK" --input inspect.json
python -B scripts/poster.py start --work "$WORK" --input draft.json
python -B scripts/poster.py review --work "$WORK" --input context.json
python -B scripts/poster.py observe --work "$WORK" --input receipt.json
python -B scripts/poster.py keep --work "$WORK"
python -B scripts/poster.py status --work "$WORK"
```

上述示例展示保留路径，review 和 observe 之间还需要宿主真实的看图调用。需修改时按审稿手记替换 keep。prompts 输出精确的审稿与复核提示，便于内网适配。拒绝时 ok 为 false，查看 issue、phase 和 selected，禁止循环重试。

原件放在工作目录下的 assets。job.assets 的每项为包含 file 单级文件名与 sha256 的对象。使用原图登记的 id 作为 slots 中 asset 的值，kind 支持 image、background 和 qr。主体照片需等比，资料不足时不得用图库替代。二维码可登记用户授权 payload 由本地生成，或者原图文件加对应 payload 供离线核对。qr 还需 group 和 caption，caption 是同组文字 ID。码仅用于还原用户资料，不会访问其内容。

新宿主可调用 prompts 读取同一套 plan、pick、author、repair、review 和 verify。只将 inventory.canvas 交给创作、修复和审稿模型，旧的 job.canvas 留在宿主。规划时只提供目录编号与名称，先独立构思可见物件。先用 audition 试放预定图位，再选图和 inspect。把挑选的图位、核心保留率、手记、可用 DOM、原件尺寸与核准文字交给作者。author 的 intent 和 css 连同宿主管理的 binding 一起提交。执行 observe 后把意图核对和实际观察一并交给审稿人。修复稿也需看图，若观察有疑虑，报告保留风险。每稿至多一次 read_image。

建议在 pick 时一并确定 headline、lines、flow_from、gap 与 focus，理由存到 intent.why。没选图库图时分区起点为空。用 layout 传 {"intent":...,"binding":...} 得到与 start 一致的结构，再给 author 输出纯 CSS。分区起点和 gap 由作者选择，gap 是分区留白，块自身的 CSS 外距会另外生效。若出现核准文字不一致，先核对原文，不可篡改。layout 不渲染也不审图。

## 字体目录与同文试排

从本 Skill 目录执行。字体读数独立于图库，不改用户的画布、用图或配色。

```sh
python -B scripts/poster.py fonts
python -B scripts/poster.py font-trial --work "$WORK" --input type.json
```

fonts 返回可选别名、字重和样张位置。font-trial 可选，仅测登记的单个字段，示例沿用上文的 heading。width 是可用净宽，size 与 tracking 是字号和字距，单位均为 CSS px。可一次提交 1 至 6 个选项，weight 填具体整数。

```json
{"id":"heading","width":760,"options":[{"family":"StudioSans","weight":800,"size":86,"tracking":1},{"family":"StudioKinetic","weight":400,"size":86,"tracking":1}]}
```

measured 为原文不折行的实测宽度，remaining 为净宽减去实测宽度。它不计入出稿次数，不生成图片，不传输文案，也不决定用哪款。模型在 draft 的 css 里写所选别名，如 `#heading{font-family:StudioKinetic,StudioSans,sans-serif;font-weight:400;font-synthesis:none}`。不用自行声明字体文件路径。已声明的标题分行仍按实际稿测量。

prompts 兼容的宿主可在创作时传入字体手记和 fonts 回执，按需传入试排数据。成稿 report.json 的 typography.fields 记录各字段 CSS 首选、请求字重、可用字重、浏览器实际使用的字体和字形数。matched 表示内置首选覆盖本字段，mixed 表示混排，fallback 表示内置首选未实际命中，unknown 表示无有效样本，untracked 表示首选使用系统或外部登记字体。weight 反映 CSS 请求，不能据此断言产生了某个原生粗细。

start、observe 和 status 的 typography.review 摘录内置字体回退和超出字重范围的情况。合格稿局改继续遵守原先的属性范围，不能替换字族。未指定新字体的旧稿保持原样。

## 局部阅读反馈

培训任务把 training.md 与设计手记一起提供给策划和创作模型，保留读者用途。审稿时用 observe 的 evidence.意图核对.局部可读性 查看当前稿，旧的低反差提示和字体验证仍保留。修复时如有几何记录，则从 evidence.实测.局部可读性 取读数。没有像素样本时查看「实测笔画」和「无实色样本行数」，不要推断未测项。选稿后 status.selected_readability 只指向 selected 稿，已回退的候选不会覆盖它。

原始读数存入各稿 report.json 的 measurements.ink。lines 按字段和行号列出墨迹外框与反差统计。crossings 为图框各边相交记录，nearest 是四边外的最近墨迹。摘要截断时可查完整报告，partial 表示采样达到资源上限。读数不包含新增业务原文或图像，不产生额外的模型看图次数，不参与稿件选择。

## 让阅读目标随首稿留存

在原有 plan 中生成 reading 数组。每项以 fields 引用核准的文字 ID 或原件槽 ID，intent 简述读者要完成的动作。不同目标可引用同一项。只存设计目标，不重写事实，不填数值样式。inventory 返回按宽换算提示。将 reading 与构想一起传给选图与作者，在 layout 和 start 的 JSON 顶层附同一份 reading。旧稿可省略。未登记的 ID 在提交前退回核对。

例如一组目标可写成 `{"fields":["day","hall"],"intent":"出门前能一起确认日期和场地"}`，实际取本次核准 ID。

首稿存档后不得在 revise 重写目标。observe 的阅读核对和 status 的 selected_hierarchy 对照原始目标；语法失败、旧稿或缺少有效测量时不推算结论。屏幕宽度换算不代表真实笔画高度。
