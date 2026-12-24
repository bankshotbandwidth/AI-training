# v6.1.0-rc.1 桌面接入与验收

安装包沿用 byd-poster-maker-v6 根目录。宿主预装 Python 3.9–3.12、[锁定的 Python 依赖](../byd-poster-maker-v6/requirements.txt)、匹配的 Chromium 与中文字体。Windows 本地执行额外依赖 pywin32 311。浏览器与第三方依赖由宿主管理，不随 Skill ZIP 分发。操作约定见[桌面速查](../byd-poster-maker-v6/references/desktop.md)。

在已安装的 Skill 根目录执行，工作目录必须已存在且由宿主授权。

```powershell
python -B scripts/poster.py doctor --work "C:\PosterWork\test01"
```

1. 确认 version 为 6.1.0-rc.1、platform 为 win32、stage 为 ready。自检使用合成文案，不读取正式任务。失败时先记录 stage 与 issue，排查解释器、权限和依赖。
2. 使用同一合成任务测试命令行和 Python 接口的续接。确认两个并发 start 只有一个成功，回退后仍能核对原稿，超时后浏览器进程已清理。
3. 真实业务验收检查工具调用、视觉回执、status 中的 closed 和 selected，以及最终 PNG 与 selected_sha256 是否一致。反馈前去除原文、路径和个人信息。

## 已验证范围

macOS 上 92 项测试通过，含 13 项桌面专项、11 项包安全检查。打包器按 606 个成员复查并隔离解压，执行自检、试放、双稿、二维码和选稿验证。相同培训样例的首稿和修订稿共六个图像文件与 v6.0 逐字节一致。审稿使用模拟回执。Windows API 分支采用模拟测试，原生 Windows、内部宿主和 SkillHub 在线验收待完成。

复验请在 v6 目录执行 README 中的测试与构建命令。交付核对见[安全校验](security.md)。需要回退时使用 [v6.0 固定版本](https://github.com/bankshotbandwidth/AI-training/tree/v6.0/v6)，注意其原生 Windows 限制。
