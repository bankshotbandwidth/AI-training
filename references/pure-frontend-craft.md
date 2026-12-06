# 纯前端平面海报权威设计法则（Pure-Frontend Graphic Craft Spec）

> 本规范融合业界顶尖前端与画布设计 Skill（如 Anthropic `frontend-design` / `canvas-design`）的核心平面美学哲学，专为 **`DeepSeek V4.1 Flash`** 在纯内网离线环境下编写高定企业海报 HTML/CSS 定制。

---

## 一、 思维切换：海报是「平面印刷品」，绝不是「后台网页」

写代码前必须彻底关闭“写 Web 管理系统 / SaaS 卡片”的习惯，切换到**平面构成设计（Editorial & Graphic Design）**思维：
- **画布尺寸**：固定宽度 `1080px`；常规一屏海报 `height: 1920px`（`9:16`），多议程/多岗位长图自动切换 `height: auto; min-height: 1920px`。
- **绝对自包含**：全部 CSS 必须内嵌在 `<style>` 中，**严禁任何 `http://` / `https://` 外链 CDN、外链字体或在线图床**。

---

## 二、 强制两段式生成（先定 Design Spec，再写 HTML）

在**自由写码分支（用户未选模板或长尾自定义场景）**中，严禁直接吐 `<html>`。必须先在思维链中锁定以下 6 项设计决策（Design Spec）：
1. **平面美学流派**：从下文四大流派中严格选定 1 个（不可混搭）；
2. **配色 Token（最多 3 色）**：`背景底色` + `主文字色` + `高对比强调色`（紧扣比亚迪品牌色系）；
3. **极端字号阶梯**：主标题 `72px~96px`（行高 `1.08~1.14`，字重 `900`）vs 副标题/正文 `19px~23px` vs 英文/编号元数据 `15px~17px`（字距 `0.18em~0.26em`）；
4. **纯代码主视觉锚点**：明确选定一种参数化几何 SVG 或巨型出血排印水印作为视觉焦点；
5. **画布高度策略**：条目少用 `fixed-9-16`，长列表用 `auto-long`；
6. **二维码槽位**：仅当用户明确提供了二维码或链接时渲染，否则采用通栏落款/指引底栏。

---

## 三、 四大比亚迪企业平面美学流派

| 流派名称 | 核心色彩与质感 | 典型结构特征 | 最佳适用场景 |
| :--- | :--- | :--- | :--- |
| **1. 瑞士国际主义网格风**<br>*(Swiss International Grid)* | 暖白特种纸 `#F3F1EC` + 碳黑 `#111315` + 比亚迪先锋红 `#D61F2C` | `1px` 可见通栏网格线、四角十字裁切准星、非对称图文双栏、超大红黑序号 | 外部招聘、内部活水、培训宣传、公告 |
| **2. 暗黑极光发布网格**<br>*(Dark Mesh Bento)* | 曜石黑 `#050811` + 科技蓝 `#0052D9` + 智算青 `#00E5FF` | 多层偏心径向弥散光、`1px` 顶部高光玻璃卡、发光时间轴节点、等距立方体 SVG | 活动议程、产品上线、技术沙龙、战报 |
| **3. 东方新古典鎏金风**<br>*(Luxury Editorial Serif)* | 玄黑暖调 `#0E0D0B` + 香槟鎏金 `#E5C384` + 象牙白 `#F5EFE6` | 双层纤细鎏金画框、四角古典折角饰线、衬线金属渐变大标题、精密星芒日晷 SVG | 商务邀请函、年度峰会、表彰盛典 |
| **4. 高警示构成主义风**<br>*(Constructivist Bold)* | 工业深海蓝 `#0B1320` + 琥珀警示黄 `#FFB800` / 比亚迪红 `#D61F2C` | 工业斜纹警示带、高对比反白标题块、巨型奖金/编号单块、锐利直角卡片 | 安全合规、极客大赛招募、行动号召 |

---

## 四、 纯代码「五大视觉质感武器」（零位图出大片感）

1. **SVG 胶片纸张噪点层（必加！消除塑料网页感）**
   ```css
   .grain-overlay {
     position: absolute; inset: 0; pointer-events: none; z-index: 50;
     opacity: 0.038; mix-blend-mode: overlay;
     background-image: url("data:image/svg+xml,%3Csvg viewBox='0 0 256 256' xmlns='http://www.w3.org/2000/svg'%3E%3Cfilter id='n'%3E%3CfeTurbulence type='fractalNoise' baseFrequency='0.82' numOctaves='3' stitchTiles='stitch'/%3E%3C/filter%3E%3Crect width='100%25' height='100%25' filter='url(%23n)'/%3E%3C/svg%3E");
   }
   ```
2. **出血巨型描边水印（排印即图形）**：`font-size: 260px~320px; color: transparent; -webkit-text-stroke: 2px rgba(...);`，类名统一使用 `.bleed-watermark` 并故意切出画布右缘。
3. **多层偏心径向弥散光**：用 2~3 个不同坐标大半径 `radial-gradient` 叠在深色背景上模拟影棚打光，绝不用单调对角线双色渐变。
4. **精密网格与印刷微装饰**：`1px` 淡色方格网 / 点阵底纹 + 四角十字裁切标（`+`）+ 等宽字体英文元数据眉标（如 `BYD GROUP // BUILD YOUR DREAMS`）。
5. **参数化几何 SVG 主视觉**：仅使用数学精确的同心圆轨、等距立方体、六边形护盾、星芒放射线、动能箭头；**绝对禁止用 SVG 手绘具象人物、手部、写实汽车或歪曲的公司 Logo**。

---

## 五、 Anti-Slop 反廉价 AI 感硬红线（必须严格遵守）

1. **严禁**默认 `#667eea → #764ba2` 廉价紫蓝渐变；
2. **严禁**全篇从上到下死板居中堆叠圆角白盒子（墓碑式后台卡片感）；
3. **严禁**中文主标题或核心卡片标题出现**末行单字寡行折行**（如 `安全用好大模 / 型`）——通过控制字数（单行 `≤ 11` 字）或使用 `white-space: nowrap` + 适配字号从源头规避；
4. **严禁**输出未替换的占位符（如 `{{title}}`、`待补充`、`Lorem ipsum`）；
5. **严禁**在用户未提供链接/图片时强行画假二维码；
6. **字体栈规范（100% 离线安全）**：
   - 无衬线：`font-family: "Bahnschrift", "Noto Sans", "Microsoft YaHei UI", "Microsoft YaHei", "DengXian", sans-serif;`
   - 衬线体：`font-family: "Noto Serif", "Georgia", "SimSun", serif;`
   - 等宽标：`font-family: "Consolas", "Bahnschrift", monospace;`
