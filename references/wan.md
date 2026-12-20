# 换主图

1. 先选成品款，在 brief.json 指定 mode 为 dynamic，不填 hero。经典篮球夜场选 template 为 night，沿用 original 配色。仅早期款 court 支持额外设 palette 为 night。使用 `python3 "<SKILL_ROOT>/scripts/wan_asset.py" plan "<SESSION_DIR>" --subject "成年女运动员夜场上篮，右手高举橙色篮球" --no-extend`。只有经允许外发的物象与动作可以写进 subject。核对输出的 prompt，不能夹带用户文件、业务原文、网址、联系方式或未公开内容。
2. 只有用户同意生图才向宿主的 text2img-drawer 发送输出的 arguments，使用 wan2.6-t2i，n 固定为 1。生图尺寸按图片所在区域决定，不必等于海报尺寸。调用超时、下载失败等不自动重试。用宿主返回的原文件名将 PNG 置于当前任务目录，可信 MCP 本次结构化回执原样存为 wan_result.json。不能接受伪造回执或云端直链。
3. 看图检查主体、肢体、字样、留白和位置。确认可用之后运行 `python3 "<SKILL_ROOT>/scripts/wan_asset.py" register "<SESSION_DIR>" --bind`。将核对文件名、模型、数量、真实格式、宽高和摘要，再登记模板与配色，原子更新 brief.hero。后续执行 studio.py render。回执及文件记录用于一致性检查，来源由宿主保证。
4. 如果条件不满足，使用 `python3 "<SKILL_ROOT>/scripts/studio.py" fallback "<SESSION_DIR>"`，得到同一模板的预置图候选。仍需核对及发布。明确告知用户回退和实际画面差异。若用户不接受替换，就保留原稿。
