# v5.3 内网部署与回退

## 安装

1. 取 [byd-poster-maker-v5.3.zip](../dist/byd-poster-maker-v5.3.zip)，校验同目录的 [byd-poster-maker-v5.3.zip.sha256](../dist/byd-poster-maker-v5.3.zip.sha256) 文件。GitHub 自动打包的仓库源码含测试和历史文件，不适合直接导入 SkillHub。
2. 解压后应只有一个顶层目录 `byd-poster-maker-v5/`，内含 `SKILL.md`、`references/`、`scripts/`、`assets/`。上传时保持该目录结构。
3. 宿主预装 Python 3.10+、Pillow、Playwright 和匹配的 Chromium。可以通过环境变量 `PLAYWRIGHT_CHROMIUM_PATH` 指定浏览器可执行文件。Linux 容器需预装浏览器运行库并允许临时目录写入。安装包只包含 Skill 资源，运行环境须另行提供。
4. 将 Skill 根目录挂为只读，给每个会话独立可写目录。配置 UTF-8。可绑定 `read_image` 做终检，`text2img-drawer` 为按需兜底。默认路径无需联网生图。
5. 新会话选择 `byd-poster-maker-v5`。保留旧安装目录及历史会话，特别是此前使用模板编号的 v4 候选版。

## 冒烟检查

在解压后的 Skill 目录执行以下命令，将规格和输出放在可写会话目录。

```bash
python scripts/poster_cli.py search-heroes --context "工程师文化节" --aspect 16:9
python scripts/poster_cli.py build /tmp/session/spec.json /tmp/session/poster_final.png --jpg
```

第一条应返回 5 张，首选横向。第二条使用[规格手册](../references/spec-schema.md)中的样例，核验返回的 `status`、`render.pass`、`pngWidth`、`pngHeight` 及实际两份图片。默认二倍导出，3:4 应为 2160 × 2880。

## 故障与回退

- 图片空白时核对 `assets/catalog.json` 的相对路径、`assets/curated_heroes/manifest.json` 和实际文件。不要只复制清单或移动已编译 HTML。换机器后应由 JSON 重新编译。
- 浏览器启动失败时检查执行权限、系统动态库、共享内存和临时目录。避免为修复启动问题放开外网。
- 节日图与文案冲突时核对主题、画幅和 `hero_id`。特殊长标题、附件、品牌指定颜色和手动偏移需看图复核。
- 回退时将宿主映射切回原目录，使用原版本会话与规格。旧 `main` 的完整提交保存在 `v4.0.0-rc.3`，架构基线为 `d0c55db`。

## 验收边界

本版在 Windows 本地完成打包、静态检查、索引核验和独立解压出图。Linux 容器、内部 SkillHub 上传及真实桌面智能体联调须在对应环境确认。
