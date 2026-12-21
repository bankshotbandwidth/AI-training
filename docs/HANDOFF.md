# 项目交接文档（Handoff Guide）— `byd-poster-maker-v4` 企业级极速海报 Skill

> **最后更新**：2026-12-22 | **当前主演进分支**：`exp/v4-architect`（v3 基线保留在 `exp/v3-procedural`，v2 基线保留在 `exp/v2-canvas`，v1 基线保留在 `main`）

---

## 1. 核心架构定位（v4 极速信息建筑内核）

面向内部 DeerFlow 桌面智能体（主力轻量模型如 DeepSeek，内网生图能力平庸且追求 `< 7 秒` 极速出图），`v4` 彻底淘汰旧版双通道历史脚本包袱，确立 **「~35 行 `poster_spec.json` 语义提炼 → `<60ms` 艺术家规则声明式编译 → `<15ms` 浏览器内存级零寡字自愈 + `@2x` 离屏渲染裁判 → HTML 逃生舱多轮微调」** 架构。

| 模块路径 | 核心职责 |
| :--- | :--- |
| `SKILL.md` | `< 5.5 KB` 极简指令（含 `license: Proprietary`，默认核心事实齐全一步极速直出，绑定内部 `read_image` 与可选兜底 `text2img-drawer`） |
| `scripts/poster_cli.py` | 统一 CLI 入口：`build`（一步编译+自愈+渲染）、`render-html`（逃生舱直渲）、`search-heroes`、`inspect-media`、`pickers`、`brand` |
| `scripts/catalog_search.py` & `assets/catalog.json` | 133 张三维元数据底图库（含原生完整钢笔线描、东方现代晶钻专利、影棚实景、全幅游园水彩），带 `forbidden_contexts` 负向排斥锁与 `subject_bbox` / `must_keep_bbox` 坐标 |
| `scripts/media_pipeline.py` | `<120ms` 离线素材驯化：讲师照双模路由（默认 `arch_frame` 圆拱画框防发丝毛边）、二维码 URL 矢量/截图净边、自定义底图显著性检测与上下边缘延伸色提取及避撞/借色吸色 |
| `scripts/procedural_art.py` | 4 类精确离线矢量 SVG 图表（`donut` / `bar` / `kpi` / `radar`）与原研哉触觉微纸纹层 |
| `scripts/compile_poster.py` | 支持 **`9:16 / 3:4 / 1:1 / 4:3 / 16:9 / 2.35:1` 六大画幅**（横版自动转译左右分栏）、四大母版骨架（单一破序原则）、五套异质字体包、七大组件积木、`smart_frame_hero`（含陌生横图全宽保主体+上下边缘同色延伸）与 3 秒声明式微调旋钮（`hero_offset_y` / `block_offset_y` / `headline_scale`） |
| `scripts/render_referee.py` | 容器安全参数启动 Chromium/Edge，内置 `AUTO_FIT_JS` 内存级自动消除全域 `≤2` 字残尾寡行，执行五维美学硬检与外网硬拦截，导出 `@2x` PNG 与 `_share.jpg` |
| `scripts/font_loader.py` / `brand_vi.py` / `make_qrcode.py` | 8 套免费商用离线 WOFF2/TTF 字体加载器（路由冻结）、7 大品牌 Opt-In 矢量 VI、零依赖 SVG 二维码编码器 |
| `references/spec-schema.md` | `poster_spec.json` 完整字段枚举与画幅容量上限速查表 |
| `dist/byd-poster-maker-v4.zip` | 面向内部 SkillHub 的白名单精简分发包（严格 `< 100 MB`） |

---

## 2. 自动化回归测试与打包命令（Windows PowerShell）

```powershell
python tests/test_v4_catalog.py
python tests/test_v4_media_and_art.py
python tests/test_v4_compiler_autofit.py
python tests/test_v4_golden_e2e_and_pack.py
```

## 3. 远端 Git 推送注意事项
- 本机全局 Git 配置了失效代理，推送/拉取时必须显式清空代理：
  ```powershell
  git -c http.proxy= -c https.proxy= push -u origin exp/v4-architect
  ```
- 严禁盲目 `git add .`，切勿误提交工作区未跟踪的个人复盘文档或本地临时测试文件。
