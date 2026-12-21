# `poster_spec.json` 声明式规格速查手册（v5.3）

## 一、 两种标准结构示范（按信息密度选松紧，一事实只出现一次！）

### 范式 A：有实质大纲 / 多岗位 / 多议程（开启 `third_eye` 卡片积木）

```json
{
  "canvas": {
    "aspect": "3:4",
    "skeleton": "S2_asymmetric_2_1",
    "mood": "08_warm_terracotta",
    "font_pack": "T3_kinetic_tech"
  },
  "backdrop": {
    "hero_id": "sc05_09",
    "custom_file": null,
    "ambient_hero_id": null,
    "corner_watermark": "EP.14",
    "hero_offset_x": 0,
    "hero_offset_y": 0
  },
  "brand": {
    "opt_in": false,
    "brand_id": "",
    "brand_mark": "",
    "use_palette": false
  },
  "first_eye": {
    "pill": "周四晚间实战公开课",
    "mega_stat": "",
    "headline": ["大模型工程化", "落地实战营"],
    "headline_style": "clean_left",
    "headline_scale": 1.0,
    "seal": ""
  },
  "second_eye": {
    "org_name": "企业大学 · 领航技术讲堂",
    "kicker": "ENGINEERING TALK // SERIES",
    "subtitle": "从幻觉治理到高可靠智能体工具链构建",
    "cross_banner": "",
    "portrait": {
      "file": "/abs/path/to/speaker.jpg",
      "name": "许知夏",
      "title": "智能平台部资深架构师"
    }
  },
  "third_eye": {
    "block_type": "grid_3_cards",
    "block_offset_y": 0,
    "items": [
      { "tag": "PART 01", "title": "复杂任务拆解", "desc": "多步工作流编排与确定性工具封装" },
      { "tag": "PART 02", "title": "评测与防退化", "desc": "构建离线黄金集与自动化裁判护栏" },
      { "tag": "PART 03", "title": "内网轻量部署", "desc": "小模型量化加速与低成本并发调优" }
    ],
    "footer": {
      "primary": "05.21（周四）19:00—21:00 · 研发中心 B2 阶梯教室",
      "secondary": "企业学堂同步直播",
      "qr_source": null,
      "style": "solid_bar"
    }
  }
}
```

### 范式 B：轻量信息（仅标题 + 嘉宾照 + 时间地点，无课程大纲 → `block_type: "none"` 大方留白！）
> **核心原则**：当用户未提供多条课程大纲/议程时，**严禁**把讲师姓名、活动时间、活动地点拆成 2~3 张卡片后再在 `subtitle` 或 `footer` 里重复抄一遍！嘉宾只放 `portrait`，时间与地点只放 `footer`，`block_type` 设为 `"none"`：

```json
{
  "canvas": { "aspect": "3:4", "skeleton": "S2_asymmetric_2_1", "mood": "08_warm_terracotta", "font_pack": "T3_kinetic_tech" },
  "backdrop": { "hero_id": "sc05_09" },
  "first_eye": { "pill": "产品创新主题沙龙", "headline": ["AI 时代的", "产品创新沙龙"] },
  "second_eye": {
    "kicker": "PRODUCT INNOVATION SALON",
    "subtitle": "探索人工智能时代的产品思维跃迁与落地实践",
    "portrait": { "file": "/abs/path/to/speaker.jpg", "name": "曹老师", "title": "特邀主讲嘉宾" }
  },
  "third_eye": {
    "block_type": "none",
    "items": [],
    "footer": { "primary": "12月15日 下午 3:00 · 利宾楼 402", "secondary": "欢迎准时到场交流", "qr_source": null }
  }
}
```

---

## 二、 枚举值与容量门禁速查

### 1. 六大画幅比例（`canvas.aspect`）
| 值 | `@1x` 画布 → `@2x` 成品 | 建议条目上限 | 自动转译规则 |
| :---: | :---: | :---: | :--- |
| `"9:16"` | `1080×1920` → `2160×3840` | `3~5` 条（超长自动延展） | 四大骨架全支持 |
| `"3:4"` | `1080×1440` → `2160×2880` | `≤ 3` 条（或纯主副标） | 紧凑竖版防空洞 |
| `"1:1"` | `1080×1080` → `2160×2160` | `≤ 3` 条极短要点 | 自动收束高度 |
| `"4:3"` | `1440×1080` → `2880×2160` | 侧栏 `3~4` 条（单列舒展） | 自动旋转为 `S3` 左右分栏（完整保留嘉宾照，按留白自动左右换轨） |
| `"16:9"` | `1920×1080` → `3840×2160` | 侧栏 `3~4` 条（单列舒展） | 自动旋转为 `S3` 左右分栏（完整保留嘉宾照，按留白自动左右换轨） |
| `"2.35:1"` | `1800×766` → `3600×1532` | 仅主副标 + 底栏（`block_type: "none"`） | 左文右景横幅 |

### 2. 十四套解耦情绪色板（`canvas.mood`）
- **清透/现代浅色**：`01_crisp_gallery`（暖白建筑朱砂）、`02_glacier_blue`（晴空冰蓝）、`03_fresh_mint`（清透薄荷）、`04_vivid_festive`（缤纷游园）、`05_trust_cobalt`（静谧钴蓝）、`06_autumn_meadow`（暖金松林户外）、`07_arch_silver`（冷银书刊）
- **东方/节庆暖纸**：`08_warm_terracotta`（暖米陶土）、`09_oriental_celadon`（宣纸青黛）、`14_festive_vermilion`（宣纸朱砂·春节/国庆/元宵华诞）
- **高定深色暗调**：`10_obsidian_gold`（曜石鎏金）、`11_aurora_cyan`（深海极光）、`12_royal_crimson`（绯红流金喜报/红底庆典）、`13_amber_alert`（工业深蓝+琥珀警示黄）

### 3. 主标题破序姿态（`first_eye.headline_style`，仅在 `S1_full_focal` 按需择一）
- `"clean_left"`：标准干净左对齐（`S2 / S3 / S4` 默认强制）
- `"micro_stagger"`：视觉黄金 `37%` 偏心 + 第二行向右缩进 `60px` 配强调色短横（如高端晚宴邀约）
- `"vertical_rl"`：东方右偏 `68%` 传统竖排 + `seal` 朱砂方印（如工程师技术金奖表彰）
- `"bouncy_wave"`：单字高低倾角波浪跳跃 + 双色跳色（如山野徒步、趣味户外活动）

### 4. 七大组件积木（`third_eye.block_type`）
- `"hairline_job_rows"`：`items: [{tag, title, desc, meta}]`（招聘岗位/简约列表）
- `"grid_3_cards"`：`items: [{tag, title, desc}]`（2~4 列等高模块卡片）
- `"matrix_2x2"`：`items: [{tag, title, desc}]`（4 宫格合规准则/核心权益）
- `"numbered_alert_bars"`：`items: [{tag, title, desc}]`（搭配 `second_eye.cross_banner` 警示横带）
- `"timeline_spine_list"`：`items: [{time, title, desc, featured}]`（未提供 `time` 时绝不编造默认时刻；`featured: true` 单场高亮，其余压暗）
- `"prize_stagger_stage"`：`items: [{tag, title, image}]` + 可选 `sessions: [{title, desc}]`（实物奖品放大错落微倾展台）
- `"chart_kpi_combo"`：`chart: {type: "bar|kpi|donut|radar", header, title, unit, items: [{label, value, max}]}` + `items: [{stat, title, desc}]`

### 5. 三秒交互微调旋钮（第 2 / 第 3 道防线声明式快调）
- `backdrop.hero_offset_y` / `backdrop.hero_offset_x`（像素整数，如 `+60` 下移底图静物、`-40` 上提底图）
- `third_eye.block_offset_y`（像素整数，如 `+36` 将岗位/卡片列表整体下移留白、`-24` 上收）
- `first_eye.headline_scale`（倍率浮点数 `0.75 ~ 1.30`，如 `1.12` 放大主标题字号）


## 底图选择与节日贺词

先运行 `poster_cli.py search-heroes --context "中秋节" --aspect 3:4`，使用返回的真实 ID。
01 外招，02 内招，03 议程，04 邀请与表彰，05 培训，06 上线与战报，07 合规，08 活动。
09 包含春节、元宵节、五一劳动节、端午节、中秋节、国庆节。10 包含元旦与三八国际妇女节。
11 包含 1024 程序员节、中国品牌日、工程师文化节。跨年归元旦。提及具体节日时优先在对应主题内选择。

新增底图带有主体保护框与文字区。简短祝福可用下列最小规格，按原图留白自动定位。
有详细事项、二维码或嘉宾时，按前面的标准结构选 S2 或 S3，避免把长文或列表叠在主体上。
节日本身不能推导企业放假、调休或值班安排。

```json
{
  "canvas": {"aspect":"3:4","skeleton":"S1_full_focal","font_pack":"T2_oriental_ceremony"},
  "backdrop": {"hero_id":"fest_f05a"},
  "first_eye": {"headline":["中秋团圆"]},
  "second_eye": {"subtitle":"月满人长久"}
}
```
