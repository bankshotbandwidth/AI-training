# 离线选字与字体核验

[阅读字体手记](../byd-poster-maker-v6/references/typography.md) · [六组同文排印](type-combinations.html) · [查看命令](../byd-poster-maker-v6/references/commands.md)

本地字体候选版基于 rc.3。原有图库和配色逻辑不变。字体选择由作者决定，审核时可以看到 Chromium 实际绘制字形的字体。

![九款样张](../byd-poster-maker-v6/assets/fonts/font-preview.webp)

## 从经验到选择

V5.3 的经典搭配兼顾了主标题的性格和正文的可读性。新手记保留了五组标题、副题、正文和署名关系，用文字讲清它们适合的阅读任务、背景条件和反例。旧版还有一个重要经验，在原有字面过宽时，考虑直立字、语义分行或重新分配宽度。新接口只提供读数，不替作者决定用哪款字，也不按场景或色板替换字体。

| 环节 | 作者决定 | 宿主负责 |
|---|---|---|
| 构思 | 指定字体是否可用，标题要表达什么，哪里要方便查找 | fonts 给出字体别名、范围和样张 |
| 试排 | 有需要时选择候选、净宽、字号和字距 | font-trial 对同一份核准字段做单行实测，返回行宽与余量 |
| 成稿 | 用 CSS 选择首选和后备，决定语义分行 | 从校验通过的本地目录按需加载，打印 PNG 和 JPG |
| 核对 | 判断混排是否符合预期，保留用户指定 | 逐字段记录实际字体与字形数，保留混排、回退和字重提示 |

宿主调用 prompts 时同步带上 typography.md 与 fonts 的结果。直接运行旧 CSS 时不会主动替换任何字体。外部原件仍需登记，内置字族以手记中的 CSS 别名引用即可。读取实际字形使用 Chromium 的 CSS.getPlatformFontsForNode。字形数量不等于 Unicode 字符数量，混排也可能来自符号或中英组合。

## 文件与许可

- V5.3 的八个原始文件按字节复用。六个文件内容是 TrueType，扩展名在 V6 校正为 .ttf。未改写字形或扩充字库。Noto Sans SC 与 Noto Serif SC 沿用原来的子集，罕见字仍可能回退。
- 鸿蒙黑体使用[华为开发者站原始资源包](https://developer.huawei.com/images/download/next/HarmonyOS-Sans.zip)里的 HarmonyOS Sans SC Bold 2.400，保留原始 TTF，独立别名 StudioHarmony。许可文本取自 [OpenHarmony 字体许可](https://raw.githubusercontent.com/openharmony/global_system_resources/master/LICENSE_Fonts)。见[随包协议](../byd-poster-maker-v6/assets/fonts/HarmonyOS.md)。
- 其余字体的原文版权与许可元数据留在文件中，随包附[署名与协议](../byd-poster-maker-v6/assets/fonts/Notices.md)。可核对 [OFL 1.1](https://openfontlicense.org/open-font-license-official-text/) 和[汇文明朝体 1.0 授权说明](https://github.com/cntrump/imitation_typeface_fonts#汇文明朝体)。企业外发或再分发按组织流程确认。

## 验证范围

本次本地执行 62 个回归测试，检查 600 个白名单成员。解压后在同一机器上重绘 30 张脱敏历史选中稿，PNG 逐字节一致。九款字体的两列样张共 18 处都命中了预期字体。另用一份合成文案、同一版式和字号验证六组搭配，标题行宽从 528 到 685 个设计像素。两次干净解压冒烟包含真实字体加载、局改保护与二维码解码。以上是本机离线结果，尚未进行新一轮 DS 在线选字测试、Linux 字体兼容测试或 SkillHub 在线上传。
