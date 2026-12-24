# v6.1 桌面接入速查

宿主提供受控 Python 3.9–3.12、本包 requirements.txt 中的依赖、匹配的 Playwright Chromium 与中文字体。Windows x64 使用本地 NTFS 独立目录，预装 pywin32 311。由宿主在安装时准备依赖并限制目录访问，不允许运行中安装依赖、自动联网或关闭浏览器沙箱。分配较短的本地绝对路径，避开网络盘、同步文件夹、链接和设备名。JSON 用 UTF-8，可带 BOM。输出为 UTF-8。

## 入口

先在已获授权的空工作目录运行一次 `python -B scripts/poster.py doctor --work "工作目录绝对路径"`。这会创建临时目录，运行固定的中文样稿并清理。不会读取现有业务任务，不占用正式稿次。环境不变时复用本轮自检结果。失败时报告 stage 和 issue，禁止伪造模块、重置版本、手写替代品冒充通过或交付未选稿。只读图库查询仍可用于排查。

- DEPENDENCY_MISSING 检查 where 指向的模块。win32api、win32file、win32con、win32job、pywintypes 均由 pywin32 提供。
- WINDOWS_JOB_UNAVAILABLE 或 WORKER_START_FAILED 请宿主检查子进程权限与进程树管理策略。
- BROWSER_UNAVAILABLE 请宿主检查 Playwright 对应的浏览器、沙箱权限，或由宿主设置 PLAYWRIGHT_CHROMIUM_PATH 指向已获准且匹配的浏览器。不得自动降低权限保护。
- UNSAFE_WORK、UNSAFE_WINDOWS_PATH 或 HOST_IO_ERROR 请检查工作目录是否已创建、路径是否规范且可写。LOCK_TIMEOUT 请先检查同一任务的其他调用，勿删除锁文件。
- 如果正式提交已有回执，先看 phase、count 和 status，不能把引擎异常当作设计建议，也不重复 start。

无命令行时可用宿主的 Python 执行工具。由宿主将安装根目录置于解释器的模块搜索路径首位，使用独立解释器避免与其他脚本包同名。下例的 work、query、draft 由宿主传入。每次调用仅在上一步成功后继续。

```python
from scripts.desktop import PosterSession

s = PosterSession(work)
health = s.doctor()
if health["ok"]:
    nodes = s.call("inventory")  # job.json 已就绪
    choices = s.audition(query, [0, 0, 1080, 550])
    # 确定素材和授权绑定后，再调用 s.start(draft)
```

s.call(命令名, 请求字典) 与 CLI 使用同一任务记录，省略字典时传空对象。s.keep()、s.status() 是同名命令的简写。宿主保留固定工作目录、原件、绑定和审稿权限。命令行和 Python 均可共用同一目录续接。操作失败先读 ok、issue；只读成功回执可省略 ok。不要把原件字节或敏感字段打印到日志。

## 输入和校验

先按 [命令](commands.md) 准备 job.json。id、revision、mode、canvas、facts、assets、slots 必填，preserve_order 可选。用 inventory 读取可用节点。原文、原件和分组由宿主固定。start 请求或 draft.json 只用下列字段。

| 字段 | 用法 |
|---|---|
| css | 必填非空 CSS，按真实画布排版，禁用脚本、外链和新文案。 |
| body | 可选的画布内部 HTML，保留所有空绑定节点、ID、分组和顺序。 |
| intent | 自动结构可用。headline、lines、flow_from、gap、focus、why 控制标题、分区和意图。不得同时传自定义 body。分行保留核准字句与顺序。 |
| art 与 binding | 无图库图时都省略。有图时 art 等于 binding.id。binding 同时包含完整 query 与 placement，后者含 slot、fit、position、lines。只绑定正式候选。 |
| reading | 可选目标数组，每项含 fields 和 intent。只引用已登记文字或原件槽 ID，修订时不可重写。 |

建议有图位后直接用一次 audition 批量比对，按需 inspect 核对一至两张。具体用法见 [素材](assets.md)。自定义结构见 [创作](authoring.md)。

## 验证和交付

生成阶段结束前完成 start 并留存回执。验证阶段按 [审稿](review.md) 先 review，真实看图后 observe。没有看图能力时不伪造回执，已过硬检的原稿可 keep 并说明限制。首稿修复或局改至多一次，候选验收后再 adopt 或 rollback。收尾只给 status 中 closed 为真、selected 有值的选中稿，PNG 和分享 JPG 以 files 为准。禁止重开任务绕过次数限制。
