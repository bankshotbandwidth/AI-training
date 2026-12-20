# 输入与边界

写文件前核对以下约定。request.txt 是宿主可选的只读原话，模型不可编写或修改。存在时，tag 只能从原话摘录，不要照搬样例。未明确活动标签就省略 tag。

- 照片、奖品、岗位只进对应清单，不能重复写入 rows。时间地点全场相同时用 date、place，分场不同则逐行进 rows。一行只有两到三列，均为非空字符串。若有四项，把日期和时间一起放在第一列，例如 ["6月1日 09:00","初赛","南区体育馆"]，facts 对应的 keep 也用这三列。不能交叉组合两场。
- 办公清单 facts 例 `{"required_text":["课程名","姓名","职务","日期和时间","地点"],"required_assets":["人像.jpg"]}`。清单各字段按原文单列，不要拼接成一句，图片文件名不属于文案。清单自动分组顺序是姓名、职务、主题，或奖品名、奖次，或岗位名、人数、工作地、说明。无需另写 asset_labels 或 required_groups 来重复清单。
- 出错看返回的 reason 和 hint，按用户原话同时核对两份 JSON，不能清空必保内容或降低标准。候选编号不等于已发布版本。只有成功 publish 后才有改稿基线。修改已发布内容时同时更新 facts，不覆盖之前的附件。

- template 用 catalog 的英文编号。省略或 auto 优先按清单类型和 title、tag 的关键词匹配，附件与清单见[办公场景](office.md)，建议从 catalog 拿到编号后明确写入，无法判断时会要求选择。每套 assets/editions/编号/design.json 都有 sample，预览文件 preview.jpg 同目录。六系列共享 assets/classic/ 下各自的构图规则，早期款使用各自目录中的 layout.css。默认沿用原图。指定内置素材用 art_id，已发布稿换背景用 [swap](art.md)。
- title 必填，短题最佳。tag 为已有活动类型，number 仅填真实赛事制式、里程、年份等。date 与 place 为全场共用。只有赛程里各自时间时不要在 date 再抄一遍。分两行的标题仍使用一个原始字符串。
- rows 是最多六行的二维数组，每行二至三项。比如 [["12月8日","18:00–19:30","一号球场"],["12月9日","18:00–19:30","二号球场"]]。details 为其他说明的字符串数组，至多七条。长度和行数上限只用于输入保护，实际容量以成品硬检和目视为准。长稿优先园区派对或论坛相应的 9:16 版本，用户锁定款式或画幅时不要自行换款。放不下就说明哪些字段冲突，先征求拆稿或精简意见。
- 可选 brand 取 byd、dynasty、ocean、denza、yangwang、fangchengbao、findreams 之一。只根据明确的标识要求启用。可选 qr 填用户提供的原始网址，或 qr_image 填会话目录下的 PNG、JPG、WebP 原码文件名，二者互斥。qr_label 为真实用途。
- 独立核对可预先提供 facts.json，例如 {"required_text":["春季职工篮球赛","3V3"],"required_groups":[{"id":"s1","keep":["08:30","参赛队签到"],"exact":true}]}。必保完整标题要按原文填写。每组字段与 rows 对应一行且顺序一致。只提供 brief 时，程序按输入逐项核对版面，无法发现上游已经漏抄的原文。
- patch.json 按字段修改，如 {"rows.1.0":"10:15","place":"北区篮球馆"}。序号从零开始。支持整体换 rows、details 和修改文字。移除可选项用 null。不能借改字切换模板或已登记的动态主图。用户要求更换本地图片时，用新文件名修改对应图片字段。若本轮另做新主图或切换模板，复制上次 poster_state.json 中 layout.brief 到新目录的 brief.json，去掉旧 hero 和 art_id，核对 mode 和 palette 后重新开始。
- 首次使用需 Python 3.10+、Pillow、Playwright、可用的 Chromium 系浏览器和本地可写任务目录。模板、字体、预置图与二维码渲染均可离线工作。

若渲染失败，查看 failedStage 与 exception。startup 通常表示浏览器或启动权限问题。失败草稿保留作排查，编号可能跳过。发布只用返回的 record，改稿读取已发布的 revision。
