# v5.0 开发交接

开发基线为 `exp/v4-architect` 的 `d0c55db`。正式分支为 `main`，标签为 `v5.0`。本版沿用结构化规格、浏览器排版检查和本地离线资源，旧候选版的模板命令通过原标签维护。

## 数据流

1. `scripts/poster_cli.py search-heroes` 调用 `catalog_search.py`。先匹配 `assets/catalog.json` 中的节日别名，命中具体节日后仅保留对应主题，再进行排除词过滤、横竖版优先和内容排序。双节可返回两个主题。
2. 原有 133 张底图继续使用原 ID，新增 `rebuild_*` 80 张与 `fest_f*` 55 张。文件相对 `assets/curated_heroes/` 定位。`manifest.json` 记录每张图的主目录，`catalog.json` 允许一图关联多个场景。两个索引的 ID 与文件必须一一对应。
3. `compile_poster.py` 处理六种画幅、四种骨架。新增图默认使用 S1。短标题且无信息列表时，默认横排标题映射到 `text_bbox`。与 `must_keep_bbox` 一起参与取景，坐标以左上角为原点，依次为左、上、右、下的归一化值。深浅色依据标注区的抽样亮度确定。明确配色、品牌、异形标题和偏移需复核。
4. `media_pipeline.py` 负责上传图、二维码与人像，`procedural_art.py` 处理图表，`render_referee.py` 进行离线渲染与检查。保持字体路由、外网拦截、事实来源和品牌授权规则。
5. 文案较多时选 S2 或 S3，时间轴用 S4。手动改 HTML 通过 `render-html` 重渲。

## 回归与打包

在仓库根目录依次执行。最后一个测试依赖上一步生成的 ZIP。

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
