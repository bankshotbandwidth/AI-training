# 从 0 到 1 落地实施与演进计划：企业办公海报 Skill（`exp/v4-architect` → `v5.3`）

> [!IMPORTANT]
> **总体工程目标**：基于 [企业海报设计组合方法论](./enterprise_poster_design_blueprint.md) 与 [从 0 到 1 全新架构方案](./zero_to_one_skill_architecture.md)，彻底舍弃早期多通道碎片模板包袱，构建一套**面向轻量大模型、不依赖在线生图、支持 `9:16 / 3:4 / 1:1 / 4:3 / 16:9 / 2.35:1` 六大画幅及用户自定义二维码/讲师照/底图**的纯内网离线海报内核，并合入 `main` 持续演进至 `v5.3`。

---

## 一、 架构演进里程碑（`v4` 重构 → `v5.3` 收敛封板）

| 阶段 / 版本 | 核心交付内容 | 解决的关键问题 |
| :--- | :--- | :--- |
| **`exp/v4-architect`**<br>*(从 0 到 1 内核重构)* | 建立 6 大高内聚离线模块（`catalog_search`、`media_pipeline`、`procedural_art`、`compile_poster`、`render_referee`、`poster_cli`）；固化四大空间骨架、五套异质字体包、六大画幅转译与浏览器 `<15ms` 零寡字内存自愈。 | 彻底告别让大模型手写 300 行 CSS 的慢速不稳定模式，确立 `~35 行 JSON → 确定性编译 → 内存自愈` 主干架构。 |
| **`v5.0`**<br>*(全场景与节日资产扩充)* | 扩充 `01~08` 八大办公场景底图并新增 `09~11` 十一大传统节日与企业文化主题（每主题含横竖画幅），补齐新增底图 `must_keep_bbox` 与 `text_bbox` 空间坐标。 | 解决春节、中秋、国庆、端午、元旦、妇女节、1024 程序员节、品牌日、工程师文化节等高频企业节庆无匹配底图的空白。 |
| **`v5.1`**<br>*(节日美学收口与感知去重轻压)* | 感知哈希去重合并为 **264 张真实唯一底图**，高保真轻压将安装包从 `96.04 MB` 降至 `~84.3 MB` 安全区；新增 `14_festive_vermilion`（宣纸朱砂）色板；修复 `S1` 顶底栏防撞、跨画幅同色长卷边缘羽化（废除 `blur(40px)` 毛玻璃硬边）与节前安全回退。 | 消除节日海报撞顶底栏、省略 `mood` 误落科技冰蓝、跨画幅硬切边及安装包逼近 100 MB 红线问题。 |
| **`v5.2`**<br>*(业务事实零遗漏与像素对比度自愈)* | 编译期注入 `#poster-fact-contract` 硬核验事实/讲师/二维码/图表零遗漏；消除议程缺省 `09:00` 虚构时刻与列表静默截断；缺失二维码文件硬报错拦截；修正 `0` 值图表；新增主标题真实渲染像素对比度抽样与内存翻色自愈；`S3` 左右留白横图 100% 满版零白雾单列分栏；升级多层业务意图检索。 | 根治横竖切换丢讲师、超量岗位被截断、错误路径变假二维码、深红底配深色字漏检及 `S3` 横图裁切浓雾问题。 |
| **`v5.3`**<br>*(去死板弹性构图与看图审稿闭环)* | 解除时间轴 `top:455px` 硬编码像素并内聚进 `.block-timeline` 容器；新增 `--has-portrait` 人像柔焦空间亲和加权与无大纲 `S2` 通铺留白；确立「一事实只放一处（有大纲开卡片 / 无大纲 `none` 留白）」双范式并激活首版 `read_image` 看图审稿。 | 彻底解决时间轴红线穿字、写实人像叠工程线框打架、轻量输入跨槽位重复抄写 3 遍的问题，同时保持架构灵气不死板。 |

---

## 二、 六大核心模块职责与接口契约

```mermaid
flowchart TD
    CLI["模块6: poster_cli.py + SKILL.md (<5.5KB)"] --> CAT["模块1: catalog.json + catalog_search.py (多层意图与空间亲和检索)"]
    CLI --> MED["模块2: media_pipeline.py (人像圆拱/二维码防假码/底图驯化 <120ms)"]
    CLI --> CMP["模块4: compile_poster.py (四骨架×五字体包×六画幅×事实契约编译 <60ms)"]
    CMP --> ART["模块3: procedural_art.py (精确零值离线SVG图表 + 触觉纸纹)"]
    CMP --> REF["模块5: render_referee.py (零寡字/像素对比度自愈 + 完整性裁判 + @2x导出)"]
```

1. **模块 1：三维语义与空间坐标底图库（[assets/catalog.json](../assets/catalog.json) + [scripts/catalog_search.py](../scripts/catalog_search.py)）**
   - 维护 **264 张** SHA-256 与 `dHash` 双重唯一离线无字底图，与 `assets/curated_heroes/manifest.json` 严格 1:1 同步；
   - 支持五层意图优先级（安全生产/数据保密红线回退 `07` > 招聘主目的与 `1024` 数量词界保护 > 清明等肃穆节气青黛水墨过滤 > 11 大节日精确别名与画幅匹配 > 常规场景语义相关性 + `--has-portrait` 人像空间亲和度）。
2. **模块 2：用户自定义素材智能驯化管线（[scripts/media_pipeline.py](../scripts/media_pipeline.py)）**
   - `prepare_portrait`：透明/高纯白底走柔和破框，实景/灰底自动走雕塑圆拱画框；
   - `prepare_qrcode`：URL 直生离线矢量 SVG，本地截图自动裁边入托盘，不存在的本地文件路径直接抛 `FileNotFoundError`；
   - `analyze_custom_backdrop`：显著性主体检测、横图竖排全宽保主体上下边缘同色延伸、WCAG 对比度校准与 14 套情绪色板映射。
3. **模块 3：离线精确矢量图表与触觉肌理引擎（[scripts/procedural_art.py](../scripts/procedural_art.py)）**
   - 纯代码生成 `donut`、`bar`、`kpi`（支持 `>4` 项多行网格）、`radar` 四类离线矢量 SVG 图表，`0` 值严格零宽度/零弧长渲染；提供全局原研哉微纸纹 CSS。
4. **模块 4：声明式空间骨架与异质字体编译器（[scripts/compile_poster.py](../scripts/compile_poster.py)）**
   - 6 大画幅（`9:16`、`3:4`、`1:1`、`4:3`、`16:9`、`2.35:1`）+ 超量 `.auto-long` 长图延展；
   - 四大骨架（`S1..S4`）全画幅保留嘉宾人像、`mega_stat`、`cross_banner` 与独立图表，议程缺省时间零虚构，时间轴线内聚于 `.block-timeline`，`S2` 无列表时自动取消空灰盘通铺底图，`S3` 原生左右留白横图满版通透单列分栏；
   - 编译输出尾部嵌入 `<script id="poster-fact-contract" type="application/json">`。
5. **模块 5：浏览器内存自愈与多维硬裁判（[scripts/render_referee.py](../scripts/render_referee.py)）**
   - 容器安全启动参数 + `http/https` 外网硬拦截 + 异常超时进程强回收；
   - 截图前执行 `Auto-Fit` 残尾寡字收行、`#poster-fact-contract` 完整性核验、三级异质字体检查及 `headlineBox` 真实渲染像素对比度抽样与内存翻色自愈。
6. **模块 6：统一 CLI 入口与精简指令（[scripts/poster_cli.py](../scripts/poster_cli.py) + [SKILL.md](../SKILL.md)）**
   - `SKILL.md` 严控 `< 5,500 bytes`（含 `license: Proprietary`，绑定内网 `read_image` 与 `text2img-drawer`）；
   - 全库运行时 `.py` 静态安全扫描 **0 命中**（`base64.b64encode`、`open(*_path)`、裸 `^ 0x5412`）。

---

## 三、 六套自动化回归测试与打包验收矩阵

每次修改运行时代码或资源后，在仓库根目录依次执行以下全部 6 套测试（详见 [开发交接](./HANDOFF.md)）：

| 序号 | 测试套件 | 验收范围与硬性指标 |
| :---: | :--- | :--- |
| 1 | [tests/test_v4_catalog.py](../tests/test_v4_catalog.py) | 底图文件完整性、坐标合法性、负向语义排斥锁与 `<10ms` 检索性能。 |
| 2 | [tests/test_v4_media_and_art.py](../tests/test_v4_media_and_art.py) | 人像圆拱/破框双模路由、URL/截图二维码处理、自定义底图吸色与 4 类离线矢量 SVG 图表。 |
| 3 | [tests/test_v4_compiler_autofit.py](../tests/test_v4_compiler_autofit.py) | 6 大画幅 `@2x` 像素尺寸、残尾寡字内存自愈、自定义宽横图防裁人扩展与 3 秒微调旋钮。 |
| 4 | [tests/test_v52_reliability_and_referee.py](../tests/test_v52_reliability_and_referee.py) | 横竖切换保讲师、议程零虚构时刻、6 岗位超量自延展、错误二维码路径硬拦截、零值图表、像素级低对比度内存自愈、`S3` 满版通透分栏、时间轴容器内聚、无大纲 `S2` 通铺留白、`--has-portrait` 空间加权及事实契约篡改负向阻断。 |
| 5 | [tests/test_v4_golden_e2e_and_pack.py](../tests/test_v4_golden_e2e_and_pack.py) | `SKILL.md < 5,500 bytes` 与静态安全红线扫描、八大办公场景 CLI 端到端 `0 Error / 0 Warn` 实渲、构建 `dist/byd-poster-maker-v5.3.zip`（`< 95 MB`）与 `.sha256` 并做包内白名单与安全复扫。 |
| 6 | [tests/test_v5_pool.py](../tests/test_v5_pool.py) | 264 张底图 SHA-256 与 `dHash` 感知哈希零重复、6 画幅几何防撞、节前安全回退、独立解压 ZIP 后 11 大节日/文化主题带完整企业署名/胶囊/底栏的跨画幅实渲验证。 |
