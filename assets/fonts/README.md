# 本地免费商用展示字体包放置目录（assets/fonts/）

本目录用于挂载**100% 离线可商用开源展示字体**。将 `.woff2` / `.ttf` / `.otf` 字体文件放入本目录后，`scripts/font_loader.py` 会自动扫描并注入 `@font-face`，**无需修改任何模板代码**即可全面升级所有海报的标题高级感。

## 推荐放置的 4 款免费商用字体（零版权风险）

| 字体槽位 | 推荐免费商用字体 | 建议文件名示例 | 适用海报风格 |
| :--- | :--- | :--- | :--- |
| **`BYDDisplayKinetic`** | 得意黑 (Smiley Sans) / 优设标题黑 | `SmileySans-Oblique.woff2` | 产品上线、极客招募、战报喜报 |
| **`BYDEditorialSerif`** | 思源宋体 Heavy / 汇文明朝体 | `SourceHanSerifCN-Heavy.woff2` | 商务邀请函、年度峰会、国风节日 |
| **`BYDEnterpriseSans`** | 阿里巴巴普惠体 3.0 / 鸿蒙黑体 | `AlibabaPuHuiTi-3-85-Bold.woff2` | 招聘、活动议程、培训宣传、安全合规 |
| **`BYDNumericDIN`** | DIN Condensed / Barlow Condensed | `DIN-Condensed-Bold.woff2` | 巨型 KPI 数字、时间轴、奖金数字 |

> 未放入字体文件时，系统自动优雅回退至本机安全字体栈（`Bahnschrift` / `Noto Sans` / `Microsoft YaHei` / `SimSun`），确保纯内网零报错。
