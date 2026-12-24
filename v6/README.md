# 企业办公海报 Skill · v6.1.0-rc.1

**[直接下载 v6.1.0-rc.1 安装包（ZIP，96.65 MB）](https://github.com/bankshotbandwidth/AI-training/releases/download/v6.1.0-rc.1/byd-poster-maker-v6.1-rc.1.zip)**

Windows 桌面模式预发布版 · [安装与自检](byd-poster-maker-v6/references/desktop.md) · [下载 SHA-256 校验文件](https://github.com/bankshotbandwidth/AI-training/releases/download/v6.1.0-rc.1/byd-poster-maker-v6.1-rc.1.zip.sha256)

![招聘、培训、产品上线、员工活动和节日问候五类实测成稿](docs/gallery/hero.jpg)

[字体手记](byd-poster-maker-v6/references/typography.md)　[同文案对照](docs/type-combinations.html)　[字体专项核验](docs/typography.md)

[rc.6 阅读规划、接入与验证范围](docs/reading-goals.md)　[阅读规划手记](byd-poster-maker-v6/references/hierarchy.md)　[rc.5 培训信息与阅读反馈](docs/readability.md)　[培训设计手记](byd-poster-maker-v6/references/tasks/training.md)

本版在规划阶段记录读者要完成的动作。首次看图先独立观察，再对照目标和实测字号、行数与空间分配决定是否修订。部分长文仍有截断或叠字风险，发布前请检查成图。

九款字体按需离线加载。模型可以借用五组搭配或自选，也可按原文测量候选字宽。成稿回传浏览器实际使用的字体。本软件使用 HarmonyOS Sans Fonts。

**[rc.3 的 P8 招聘与培训专项](docs/p8.md)**　[下载 12 题公开对照页](https://github.com/bankshotbandwidth/AI-training/raw/refs/tags/v6.0/v6/docs/p8-comparison.html)　[新样例](docs/p8/)

31 题中 30 题通过技术检查。招聘 14/14，培训 13/14。两题在首稿前兼容规划格式后续接。工作坊样例出现碰撞，未交付。技术合格稿中仍有低反差漏判。旧版验收与示例另行保留。

当前支持按真实图位比较候选、按模型指定的语义行排标题、跨场景检索、长文自动撑高，以及图文边界与核心框裁切核验。移除了五张深色发光科技底图，保留 262 张。

把办公文案和已授权附件交给宿主。模型自己决定信息主次、构图和图文关系，程序在本地检索图、绑定原件、渲染并核对事实。通过硬检的首稿始终单独保存。若读者确实受到影响，可以申请一次局部修改，再核对结果。

### 想先看看实测效果？

- [下载 P7 历史对照页](https://github.com/bankshotbandwidth/AI-training/raw/refs/tags/v6.0/v6/docs/review.html)，用浏览器打开后可看 38 张历史合成稿与 5 张新增公开样例，切换首稿、修订与最终选择。[同一批次明细](docs/review.csv)
- [下载 262 张素材浏览页](https://github.com/bankshotbandwidth/AI-training/raw/refs/tags/v6.0/v6/docs/library.html)，按场景、方向、明暗和物件词筛选。可打开核心区域和建议文字区。本页含缩略图，Skill ZIP 内含原尺寸图库。
- [查看出图文件](docs/gallery/)与[实际操作示例](docs/workshop/)。所有公开任务和演示码均为合成资料，不能作为真实通知或报名入口。

### 五个常用场景

| 招聘 · 先找岗位和条件 | 培训 · 读清时间和教室 | 产品上线 · 认出操作入口 |
|---|---|---|
| [![工程岗位内招](docs/gallery/V16.jpg)](docs/gallery/V16.jpg) | [![协作引导实战课](docs/gallery/S02.jpg)](docs/gallery/S02.jpg) | [![会议录音转写](docs/gallery/V32.jpg)](docs/gallery/V32.jpg) |

| 活动 · 区分比赛和报名 | 节日 · 给祝福留白 | 邀请 · 先看时间地点 |
|---|---|---|
| [![员工篮球赛](docs/gallery/V21.jpg)](docs/gallery/V21.jpg) | [![新春贺卡](docs/gallery/S05.jpg)](docs/gallery/S05.jpg) | [![合作伙伴开放日](docs/gallery/V20.jpg)](docs/gallery/V20.jpg) |

图中培训与节日稿来自新增演示，其他来自既有合成成稿的本轮复核。非公开业务全文、员工联系资料、真实工作目录和接口凭证未纳入分发。

## 使用方法

本次新增 [Windows 本地自检与 Python 接口](byd-poster-maker-v6/references/desktop.md)。安装后先在授权的独立工作目录运行 doctor，确认 version 为 6.1.0-rc.1 且 stage 为 ready。自检无须真实业务材料。详情见[交接和验证范围](docs/HANDOFF.md)。

1. [直接下载 V6 安装包](https://github.com/bankshotbandwidth/AI-training/releases/download/v6.1.0-rc.1/byd-poster-maker-v6.1-rc.1.zip)，校验摘要后在获准的 Skill 管理界面安装。不要把仓库源码或整条分支当作 Skill ZIP。压缩包首层是 `byd-poster-maker-v6/`，其下直接包含 `SKILL.md`。
2. 由宿主预装 [Python 依赖](byd-poster-maker-v6/requirements.txt)、匹配的 Chromium 和简体中文字体。使用 Python 3.9 至 3.12。Windows 本地模式需要 pywin32 311，详见[桌面接入速查](byd-poster-maker-v6/references/desktop.md)。保留 Chromium 沙箱，运行时不下载依赖。
3. 给宿主提供原始文案、指定画幅或发布媒介。图片原件放在独立工作目录。阅读 [Skill 入口](byd-poster-maker-v6/SKILL.md) 和 [宿主命令](byd-poster-maker-v6/references/commands.md)。
4. 真实看图由宿主的 `read_image` 执行。若服务不可用，已有合格首稿可以保留，并注明未进行视觉复核。在线服务与模型密钥均不在安装包内。图库优先，补图工具 `text2img-drawer` 只在已获授权且宿主支持时使用。

### 从源码复现一个首稿

在本页所在的 `v6/` 目录、装好运行依赖后执行下列命令。使用全新目录，避免混用旧记录。

```sh
WORK="$(mktemp -d)"
WORK="$(cd "$WORK" && pwd -P)"
cp docs/workshop/job.json docs/workshop/draft.json "$WORK/"
python3 -B byd-poster-maker-v6/scripts/poster.py start --work "$WORK" --input draft.json
python3 -B byd-poster-maker-v6/scripts/poster.py keep --work "$WORK"
python3 -B byd-poster-maker-v6/scripts/poster.py status --work "$WORK"
```

以上命令离线复现工作坊的已保存设计并保留首稿，无付费调用。需要看图或实际修改时，在 keep 之前按[完整运行讲解](docs/visual-workflow.md)执行。输出尺寸与字体随运行环境而异。

## rc.1 设计与审稿验收记录

| 样本 | 硬检后可交付 | 平均流程耗时 | 平均流程 Token |
|---|---:|---:|---:|
| 已有 38 张成稿 | 38 | 7.52 秒 | 4,004 |
| 11 条脱敏新增任务 | 9 | 15.98 秒 | 10,131 |
| 5 条公开展示任务 | 5 | 17.18 秒 | 9,401 |

这是一轮开发验收，包含输入格式修正后的续接和既有两稿的兼容性复验。旧稿从重建开始计时。新增任务从规划开始计时。49 个指定样本中有 7 次采用局改，独立 AI 看图复核认为 5 次改善、1 次相当、1 次原稿更好。另有两份密集招聘稿两次都未通过硬检，未强行交付。数字不代表真实用户满意度，详见[完整统计](docs/acceptance.md)。

## 构建与安全

```sh
python3 -B -m unittest discover -s qa -t . -v
python3 -B tools/package.py --check
python3 -B tools/package.py
python3 -B tools/package.py --verify
```

[构建入口](tools/package.py)在创建 ZIP 前强制检查 606 个白名单成员，写入临时包后逐项复读、校验摘要并在独立目录生成两张带演示码的图片。全部成功才替换候选文件。已按历史 SkillHub 规则本地检查，未在公司 SkillHub 提交或认证。另见[变更与安全边界](docs/security.md)。

V6 与仓库根目录中的 V5.3 并存。本候选版基于 [v6.0](https://github.com/bankshotbandwidth/AI-training/tree/v6.0/v6)。Windows 真机和桌面宿主验收待完成。
