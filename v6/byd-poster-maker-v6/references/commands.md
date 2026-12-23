# 工作目录和命令

需要 Python 3.9 至 3.12、requirements.txt 中的依赖、匹配的 Chromium 及系统中文字体。由宿主预装，安装时不读取私人资料。运行阶段离线。浏览器沙箱不可用时应由管理员排查。Windows 可使用 Linux 容器。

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
