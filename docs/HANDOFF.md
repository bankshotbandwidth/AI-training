# v5.3 开发交接

开发基线为 `v5.2`（`ecf6b97`，架构源自 `exp/v4-architect` `d0c55db`）。正式分支为 `main`，标签为 `v5.3`。本版遵循「代码只兜物理底线、审美松紧交给极简原则与首版看图审稿」的收敛边界。

## 数据流

1. `scripts/poster_cli.py search-heroes` 调用 `catalog_search.py` 执行多层意图检索：优先识别安全生产/数据保密红线（回退 `07_security_compliance`，零喜庆错配）、招聘主目的与 `1024` 单位词界保护（防误判程序员节）及清明等肃穆节气（限定青黛/水墨素雅图）；其余匹配节日别名、排除词过滤、横竖版优先与内容排序。
2. 剔除 4 组像素级重复编码图后（旧 ID `sc01_11/sc02_13/sc04_11/sc07_08` 通过别名无缝指向 `v4_lineart_*`），全库共 **264 张真实唯一底图**（含 `rebuild_*` 80 张与 `fest_f*` 55 张）。`manifest.json` 与 `catalog.json` 的 ID、路径与属性一一对应，且通过 `dHash` 感知哈希去重校验。
3. `compile_poster.py` 处理六种画幅、四种骨架与 14 套情绪色板（含 `14_festive_vermilion` 宣纸朱砂），在全画幅与四骨架间完整保留嘉宾人像、`mega_stat`、`cross_banner` 与独立图表，取消全部列表静默截断（议程缺省时间绝不虚构 `09:00`），无效 `hero_id` 自动语义回退，并在 HTML 尾部嵌入 `#poster-fact-contract`。`S3` 采用局部角落光晕替代全幅浓雾、侧栏卡片单列舒展并支持按留白自动左右换轨。
4. `media_pipeline.py` 负责上传图、二维码（缺失本地二维码图片直接抛 `FileNotFoundError` 阻断假码生成）与人像，`procedural_art.py` 处理精确零值图表，`render_referee.py` 执行零寡字自愈、`#poster-fact-contract` 完整性核验、三级字体异质性检查及主标题真实渲染像素对比度内存自愈，`assets/pickers/` 提供与四大骨架和 14 套色板一致的速览双墙。保持字体路由、外网拦截、事实来源和品牌授权规则。
5. 文案较多时选 S2 或 S3，时间轴用 S4。手动改 HTML 通过 `render-html` 重渲。

## 回归与打包

在仓库根目录依次执行全部六套测试。第 5 步自动构建 `dist/byd-poster-maker-v5.3.zip`（`< 90 MB`）并同步写入 `.sha256`，第 6 步对独立解压包执行感知去重与带完整企业署名/胶囊/底栏的 11 主题跨画幅实渲验证。

```bash
python tests/test_v4_catalog.py
python tests/test_v4_media_and_art.py
python tests/test_v4_compiler_autofit.py
python tests/test_v52_reliability_and_referee.py
python tests/test_v4_golden_e2e_and_pack.py
python tests/test_v5_pool.py
```

打包白名单以清单中的文件及各目录速览墙为准。包必须小于 100,000,000 字节。重打后重新计算 SHA-256。独立解压测试在临时目录运行，覆盖 11 个主题、6 种画幅和两种导出格式。
本次另对 135 张新增图各试排一次短标题，核验图片加载及标题位置，抽查 16 个[横竖版样例](posters_v5.jpg)。此处的坐标计算覆盖全部六画幅，浏览器试排按原图方向选择 3:4 或 16:9。

详见[设计方法论](enterprise_poster_design_blueprint.md)、[从 0 到 1 架构方案](zero_to_one_skill_architecture.md)、[实施与演进计划](v4_implementation_plan.md)、[安装与回退](DEPLOYMENT_GUIDE.md)、[规格](../references/spec-schema.md)和[问题记录](ISSUE_FIX_LOG.md)。
