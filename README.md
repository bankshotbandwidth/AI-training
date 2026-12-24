# 企业办公海报制作 Skill

**[直接下载 v6.1.0-rc.1 安装包（ZIP，96.65 MB）](https://github.com/bankshotbandwidth/AI-training/releases/download/v6.1.0-rc.1/byd-poster-maker-v6.1-rc.1.zip)**

Windows 桌面模式预发布版 · [安装与自检](v6/byd-poster-maker-v6/references/desktop.md) · [下载 SHA-256 校验文件](https://github.com/bankshotbandwidth/AI-training/releases/download/v6.1.0-rc.1/byd-poster-maker-v6.1-rc.1.zip.sha256)

## v5.3

[v5.3 安装包](dist/byd-poster-maker-v5.3.zip) · [设计方法论](docs/enterprise_poster_design_blueprint.md) · [从 0 到 1 架构方案](docs/zero_to_one_skill_architecture.md) · [实施与演进计划](docs/v4_implementation_plan.md) · [部署指南](docs/DEPLOYMENT_GUIDE.md) · [规格手册](references/spec-schema.md) · [版本记录](CHANGELOG.md)

本版基于 `exp/v4-architect`。智能体把需求提炼成 JSON，编译器负责排版，浏览器检查换行和越界，导出高清 PNG 和分享 JPG。字体、主视觉和图表都可离线使用。支持 9:16、3:4、1:1、4:3、16:9 和 2.35:1。

![节日贺词横竖版示例](docs/posters_v5.jpg)

## 这次增加了什么

剔除 4 组重复编码图后保留全部唯一底图，八类办公场景各新增 10 张，另增 11 个节日与企业文化主题（每主题 4 竖 1 横），经感知哈希去重共 **264 张唯一底图**。

- **业务事实零遗漏与零虚构（v5.2）**：议程未提供时刻时绝不编造 `09:00`；讲师照片/姓名/头衔、巨型数字与独立图表在横竖全画幅与四骨架间 100% 保留；取消岗位/议程/KPI 列表静默截断并支持超量自动延展长图；二维码本地文件缺失直接报错拦截，无效 `hero_id` 自动语义回退；渲染器内置 `#poster-fact-contract` 完整性核验与真实渲染像素对比度内存自愈。
- **多层业务意图检索与 `S3` 通透构图（v5.2）**：输入“端午放假通知”时优先限定端午图；“国庆/春节期间数据保密或安全生产”优先按业务目的回退至 `07` 严肃安全合规池，“清明放假”匹配素雅青黛水墨，“招聘 1024 名额”隔离程序员节误触发。`S3` 左右分栏去除全屏浓白雾、侧栏卡片自动单列舒展并支持按留白左右换边。涉及放假、调休、值班的日期和安排须由用户提供。
- 新增 135 张图均带主体保护框和文字区。`S1` 自动避让顶栏署名与底栏落款，跨画幅采用同色长卷边缘羽化（彻底废除硬切毛玻璃边），省略 `mood` 时自动按节庆匹配宣纸朱砂（`14_festive_vermilion`）、青黛、暖陶或鎏金配色及宋明异质字体；`vertical_rl` 东方竖排自动避开右置梅枝/花灯。
- 直接指定底图 ID 可固定画面。换图时修改 `backdrop.hero_id` 并重新编译，保留原文案和用户附件。

## 按场景看图

| 编号 | 场景与底图速览 | 张数 |
| --- | --- | ---: |
| 01 | [外部招聘](assets/curated_heroes/01_external_recruitment/heroes_sheet.jpg) | 25 |
| 02 | [内部招聘](assets/curated_heroes/02_internal_recruitment/heroes_sheet.jpg) | 27 |
| 03 | [活动议程](assets/curated_heroes/03_event_agenda/heroes_sheet.jpg) | 29 |
| 04 | [商务邀请与表彰](assets/curated_heroes/04_invitation/heroes_sheet.jpg) | 25 |
| 05 | [培训与座谈](assets/curated_heroes/05_training_promo/heroes_sheet.jpg) | 25 |
| 06 | [产品上线与战报](assets/curated_heroes/06_product_launch/heroes_sheet.jpg) | 26 |
| 07 | [安全合规](assets/curated_heroes/07_security_compliance/heroes_sheet.jpg) | 22 |
| 08 | [工会与户外活动](assets/curated_heroes/08_event_recruitment/heroes_sheet.jpg) | 30 |
| 09 | [春节、元宵、五一、端午、中秋、国庆](assets/curated_heroes/09_festivals/heroes_sheet.jpg) | 30 |
| 10 | [元旦与跨年、三八国际妇女节](assets/curated_heroes/10_new_year_and_care/heroes_sheet.jpg) | 10 |
| 11 | [1024 程序员节、中国品牌日、工程师文化节](assets/curated_heroes/11_engineering_and_brand/heroes_sheet.jpg) | 15 |

[查看全部 55 张节日与企业文化底图](docs/festivals_v5.jpg) · [检索索引](assets/catalog.json) · [文件清单](assets/curated_heroes/manifest.json)

## 快速上手

在安装目录中检索底图。返回值包含 ID、构图描述、尺寸和留白位置。

```bash
python scripts/poster_cli.py search-heroes --scene 09 --context "中秋节" --aspect 3:4
```

将以下内容保存为 `spec.json`。

```json
{
  "canvas": {"aspect":"3:4","font_pack":"T2_oriental_ceremony"},
  "backdrop": {"hero_id":"fest_f05a"},
  "first_eye": {"headline":["中秋团圆"]},
  "second_eye": {"subtitle":"月满人长久"}
}
```

```bash
python scripts/poster_cli.py build spec.json poster_final.png --jpg
```

会生成 `draft_v1.html`、`poster_final.png` 和 `poster_final_share.jpg`。工作区应独立于只读安装目录。生产环境将输入和输出路径换为会话绝对路径。

## 迁移和维护

本版入口为 `scripts/poster_cli.py`，目录名为 `byd-poster-maker-v5`。旧版 `v4.0.0-rc.3` 的模板会话和命令行接口与此版本不同，请保留旧环境用于历史会话。参见[开发交接与测试](docs/HANDOFF.md)。
