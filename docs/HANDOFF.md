# v5.1 开发交接

开发基线为 `v5.0`（`aab7a1b`，架构源自 `exp/v4-architect` `d0c55db`）。正式分支为 `main`，标签为 `v5.1`。本版沿用结构化规格、浏览器排版自愈检查和本地离线资源。

## 数据流

1. `scripts/poster_cli.py search-heroes` 调用 `catalog_search.py`。若命中安全合规警示或事故通报触发词，优先安全降级至 `07_security_compliance`（严禁返回喜庆节日图且绝不返回 0 结果）；否则先匹配 `assets/catalog.json` 中的节日别名、排除词过滤、横竖版优先与内容排序（重阳/冬至/七夕等泛节气自动路由至温润东方/社交池）。
2. 剔除 4 组像素级重复编码图后（旧 ID `sc01_11/sc02_13/sc04_11/sc07_08` 通过别名无缝指向 `v4_lineart_*`），全库共 **264 张真实唯一底图**（含 `rebuild_*` 80 张与 `fest_f*` 55 张）。`manifest.json` 与 `catalog.json` 的 ID、路径与属性一一对应，且通过 `dHash` 感知哈希去重校验。
3. `compile_poster.py` 处理六种画幅、四种骨架与 14 套情绪色板（含新增 `14_festive_vermilion` 宣纸朱砂）。新增图省略 `mood` 与 `font_pack` 时按节庆/载体自动匹配宣纸朱砂、青黛、暖陶或绯红鎏金配色及宋明三级异质字体，保持主副标明度层次；`S1` 文字区自动扣除顶栏/底栏安全边界防撞，跨画幅采用同色长卷边缘羽化（零 `blur(40px)` 硬切边），`vertical_rl` 自动避开右置主景。
4. `media_pipeline.py` 负责上传图、二维码与人像，`procedural_art.py` 处理图表，`render_referee.py` 进行离线渲染与检查，`assets/pickers/` 提供与 v5.1 四大骨架和 14 套色板一致的速览双墙。保持字体路由、外网拦截、事实来源和品牌授权规则。
5. 文案较多时选 S2 或 S3，时间轴用 S4。手动改 HTML 通过 `render-html` 重渲。

## 回归与打包

在仓库根目录依次执行。第 4 步自动构建 `dist/byd-poster-maker-v5.1.zip`（`< 90 MB`）并同步写入 `.sha256`，第 5 步对独立解压包执行感知去重与带完整企业署名/胶囊/底栏的 11 主题跨画幅实渲验证。

```bash
python tests/test_v4_catalog.py
python tests/test_v4_media_and_art.py
python tests/test_v4_compiler_autofit.py
python tests/test_v4_golden_e2e_and_pack.py
python tests/test_v5_pool.py
```

打包白名单以清单中的文件及各目录速览墙为准。包必须小于 100,000,000 字节。重打后重新计算 SHA-256。独立解压测试在临时目录运行，覆盖 11 个主题、6 种画幅和两种导出格式。
本次另对 135 张新增图各试排一次短标题，核验图片加载及标题位置，抽查 16 个[横竖版样例](posters_v5.jpg)。此处的坐标计算覆盖全部六画幅，浏览器试排按原图方向选择 3:4 或 16:9。

详见[安装与回退](DEPLOYMENT_GUIDE.md)、[规格](../references/spec-schema.md)和[问题记录](ISSUE_FIX_LOG.md)。
