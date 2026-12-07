#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Test Suite for Opt-In Enterprise Brand VI & Dual-Theme Vector SVG Logo Library.
Verifies:
  1. Pure Opt-In Default (Zero-Impact): existing posters without use_brand_logo/use_brand_palette
     never inject SVG logos or override palettes.
  2. All 7 BYD Group brands (byd, denza, yangwang, fangchengbao, findreams, dynasty, ocean)
     have valid light_bg.svg, dark_bg.svg, and calibrated light/dark VI palettes.
  3. Real @2x rendering across render_template, compose_blocks, and layout_archetypes
     with 0 Error / 0 Warning and 0 external requests.
"""
import sys
from pathlib import Path
from PIL import Image

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))

from brand_vi import list_available_brands, get_brand_logo_data_uri, get_brand_palette
from render_template import render_state_to_html
from compose_blocks import compose_blocks_to_html
from layout_archetypes import render_archetype_to_html
from render_and_inspect import render_poster

CUR = ROOT / "assets" / "curated_heroes"
OUT = ROOT / "workspace" / "test_brand_vi"
OUT.mkdir(parents=True, exist_ok=True)


def run_tests():
    # 1. Registry & asset integrity
    brands = list_available_brands()
    expected = {"byd", "denza", "yangwang", "fangchengbao", "findreams", "dynasty", "ocean"}
    assert expected.issubset(set(brands)), f"Missing brands: {expected - set(brands)}"
    for b in sorted(expected):
        l_uri, entry = get_brand_logo_data_uri(b, dark_bg=False)
        d_uri, _ = get_brand_logo_data_uri(b, dark_bg=True)
        lp = get_brand_palette(b, dark=False)
        dp = get_brand_palette(b, dark=True)
        assert l_uri and l_uri.startswith("data:image/svg+xml;base64,"), f"{b} light_bg.svg missing"
        assert d_uri and d_uri.startswith("data:image/svg+xml;base64,"), f"{b} dark_bg.svg missing"
        assert lp and dp and lp["accent"] and dp["accent"], f"{b} palettes incomplete"
    print(f"[PASS] VI-1: All {len(expected)} brands verified (14 dual-theme SVGs + 14 light/dark VI palettes)")

    # 2. Pure Opt-In Default (Zero-Impact Check)
    default_state = {
        "scenario_id": "01_external_recruitment",
        "brand": {"brand_mark": "BYD", "org_name": "工程研究院"},
        "content": {
            "kicker": "DEFAULT TEST",
            "title": "默认不接管校验测试",
            "subtitle": "未显式开启时严禁自动注入 SVG Logo",
            "list_items": [{"title": "岗位一", "desc": "职责说明"}],
        },
        "qrcode": {"enabled": False},
    }
    html_default = render_state_to_html(default_state)
    assert "data:image/svg+xml;base64," not in html_default, "Default render unexpectedly injected SVG logo!"
    print("[PASS] VI-2: Pure Opt-In verified (default render injects zero SVG logos)")

    # 3. Real Opt-In Renders across all 3 engines
    cases = [
        (
            "01_byd_compose",
            compose_blocks_to_html({
                "title": "BYD 品牌 VI 示范",
                "aspect_ratio": "9:16",
                "brand_id": "byd",
                "use_brand_logo": True,
                "use_brand_palette": True,
                "footer_style": "minimal_line",
                "bg_pattern": "none",
                "ai_hero": {"enabled": True, "hero_path": str(CUR / "01_external_recruitment/hero_05.jpg"), "slot_style": "full_bleed_top", "stage_height": 640},
                "blocks": [
                    {"type": "masthead", "brand_mark": "BYD", "org_name": "工程研究院 · 电池架构部", "badge": "2026 专家社招"},
                    {"type": "hero", "kicker": "BYD OFFICIAL VI // LIGHT", "title": "诚聘固态电池与热管理专家", "title_highlight": "固态电池", "subtitle": "启用比亚迪官方 2022 矢量标与品牌标准红", "svg_type": "none"},
                    {"type": "kpi_wall", "items": [{"num": "F-H级", "label": "核心专家岗", "sub": "深圳 · 西安"}, {"num": "5天", "label": "极速定薪", "sub": "直面研发总监"}]},
                    {"type": "footer", "title": "简历直投：battery-hr@byd.com", "lines": ["Opt-In 品牌 VI 实测示范"], "badge_text": "热招中"},
                ],
            }),
        ),
        (
            "02_denza_archetype",
            render_archetype_to_html({
                "brand_id": "denza",
                "brand_mark": "腾势",
                "use_brand_logo": True,
                "use_brand_palette": True,
                "org_name": "深圳湾旗舰体验中心",
                "badge": "VIP 私享邀约",
                "kicker": "DENZA OFFICIAL VI // PRIVATE PREVIEW",
                "title": "鎏金午后 · 尊享茶叙",
                "subtitle": "启用腾势官方水滴矢量标与鲸海深蓝品牌标准色",
                "hero_path": str(CUR / "04_invitation/hero_07.jpg"),
                "items": [
                    {"time": "14:30", "title": "定制花艺茶歇与迎宾", "desc": "深圳湾一号品牌展厅"},
                    {"time": "15:15", "title": "旗舰座舱一对一静谧品鉴", "desc": "专属顾问深度体验"},
                ],
                "footer_title": "恭候阁下拨冗光临 · 限席 12 位",
                "footer_lines": ["礼宾专线：0755-8888-9900"],
            }, "ceremonial_center"),
        ),
        (
            "03_yangwang_template",
            render_state_to_html({
                "scenario_id": "04_invitation",
                "brand": {"brand_id": "yangwang", "brand_mark": "仰望", "org_name": "高端品牌体验中心", "use_brand_logo": True, "use_brand_palette": True},
                "content": {
                    "kicker": "YANGWANG OFFICIAL VI // 敬呈尊鉴",
                    "title": "仰望极致 · 私人品鉴晚宴",
                    "subtitle": "启用仰望甲骨文鎏金矢量标与黑金品牌标准色",
                    "meta_tags": ["2026 年 11 月 18 日 18:30", "深圳湾柏悦酒店", "正装出席"],
                    "list_items": [
                        {"title": "红毯迎宾与弦乐酒会", "desc": "高空观景露台 · 尊享礼宾"},
                        {"title": "东方极境座舱私享品鉴", "desc": "首席设计师亲述工艺美学"},
                        {"title": "米其林主厨定制晚宴", "desc": "星厨臻选菜单 · 佳酿品鉴"},
                    ],
                    "footer_title": "敬候光临 · 专席静候",
                    "footer_lines": ["专属礼宾顾问：顾小姐 138-0000-8899"],
                },
                "qrcode": {"enabled": False},
            }),
        ),
        (
            "04_fangchengbao_compose",
            compose_blocks_to_html({
                "title": "方程豹 VI 示范",
                "aspect_ratio": "9:16",
                "brand_id": "fangchengbao",
                "use_brand_logo": True,
                "use_brand_palette": True,
                "footer_style": "tinted_card",
                "bg_pattern": "none",
                "ai_hero": {"enabled": True, "hero_path": str(CUR / "02_internal_recruitment/hero_04.jpg"), "slot_style": "full_bleed_top", "stage_height": 620},
                "blocks": [
                    {"type": "masthead", "brand_mark": "方程豹", "org_name": "数字化营销中心", "badge": "内部活水"},
                    {"type": "hero", "kicker": "FANGCHENGBAO OFFICIAL VI", "title": "聚光同行 · 寻找内部拍档", "title_highlight": "聚光同行", "subtitle": "启用方程豹官方矢量标与旷野燃橙标准色", "svg_type": "none"},
                    {"type": "kpi_wall", "items": [{"num": "100%", "label": "司龄绩效保留", "sub": "安心转岗"}, {"num": "7天", "label": "极速面谈反馈", "sub": "严格保密"}]},
                    {"type": "footer", "title": "内网搜索「方程豹活水」即可自荐", "lines": ["联系人：林经理"], "badge_text": "绿色通道"},
                ],
            }),
        ),
        (
            "05_findreams_template",
            render_state_to_html({
                "scenario_id": "02_internal_recruitment",
                "brand": {"brand_id": "findreams", "brand_mark": "弗迪", "org_name": "电池工艺工程部", "use_brand_logo": True, "use_brand_palette": True},
                "content": {
                    "kicker": "FINDREAMS OFFICIAL VI // 内部活水",
                    "title": "跨越边界，解锁职业新赛段",
                    "subtitle": "启用弗迪官方矢量标与弗迪科技蓝标准色",
                    "meta_tags": ["司龄职级全保留", "深圳坪山 / 西安高新"],
                    "list_items": [
                        {"title": "电芯极片工艺高级工程师", "desc": "主导新一代刀片电池高速涂布良率提升"},
                        {"title": "智能制造产线自动化架构师", "desc": "负责视觉质检与产线 PLC/MES 闭环协同"},
                    ],
                    "footer_title": "内部推荐与自荐通道",
                    "footer_lines": ["登录内部 OA「活水广场」搜索岗位编号"],
                },
                "qrcode": {"enabled": False},
            }),
        ),
        (
            "06_dynasty_archetype",
            render_archetype_to_html({
                "brand_id": "dynasty",
                "brand_mark": "王朝",
                "use_brand_logo": True,
                "use_brand_palette": True,
                "org_name": "品牌视觉与设计中心",
                "badge": "雅集",
                "kicker": "DYNASTY OFFICIAL VI // ORIENTAL",
                "title": "山水入画 · 国潮雅集",
                "subtitle": "启用王朝网汉唐朱砂红矢量标与东方美学标准色，邀您共赏龙颜设计新境。",
                "hero_path": str(CUR / "04_invitation/hero_02.jpg"),
                "items": [
                    {"time": "14:30", "title": "焚香净手 · 签到入席", "meta": "宋韵茶歇与非遗漆艺"},
                    {"time": "15:00", "title": "色彩材料与东方哲思", "meta": "首席设计师现场分享"},
                    {"time": "16:15", "title": "实车光影鉴赏专访", "meta": "光影长廊自由品鉴"},
                ],
                "footer_title": "谨备薄茗 · 静候雅临",
                "footer_lines": ["着装建议：新中式或商务休闲"],
                "qrcode": {"enabled": True, "value": "https://rsvp.byd.com/dynasty", "caption": "扫码确认赴约"},
            }, "vertical_oriental"),
        ),
        (
            "07_ocean_compose",
            compose_blocks_to_html({
                "title": "海洋网 VI 示范",
                "aspect_ratio": "9:16",
                "brand_id": "ocean",
                "use_brand_logo": True,
                "use_brand_palette": True,
                "footer_style": "accent_band",
                "bg_pattern": "none",
                "blocks": [
                    {"type": "masthead", "brand_mark": "海洋网", "org_name": "终端零售培训部", "badge": "星火认证课"},
                    {"type": "hero", "kicker": "OCEAN OFFICIAL VI // RETAIL", "title": "金牌产品顾问实战特训", "title_highlight": "金牌产品顾问", "subtitle": "启用海洋网科技蓝矢量标与品牌标准色，拆解新能源核心卖点", "svg_type": "none"},
                    {"type": "framed_cutout", "hero_path": str(CUR / "05_training_promo/hero_02.jpg"), "height": 480, "left_badge": "OCEAN NETWORK", "right_badge": "今晚 19:30 直播"},
                    {"type": "timeline", "title": "直播两大核心干货", "items": [
                        {"time": "模块一", "title": "三电技术通俗话术 3 分钟讲透", "meta": "客户听得懂、记得住的场景化表达"},
                        {"time": "模块二", "title": "高意向试驾黄金 15 分钟动线", "meta": "从上车体验到异议化解全流程示范"},
                    ]},
                    {"type": "footer", "title": "扫码进入今晚学习直播间", "lines": ["完成课后测验即可领取官方认证电子徽章"], "qrcode": {"enabled": True, "value": "https://learn.internal/ocean-star", "caption": "扫码进直播间"}},
                ],
            }),
        ),
    ]

    pngs = []
    for name, html_str in cases:
        hp = OUT / f"{name}.html"
        hp.write_text(html_str, encoding="utf-8")
        out_png = OUT / f"{name}.png"
        rep = render_poster(hp, out_png, scale=2, auto_long=False)
        errs = [i for i in rep.get("issues", []) if i.get("severity") == "ERROR"]
        warns = [i for i in rep.get("issues", []) if i.get("severity") == "WARNING"]
        blocked = rep.get("externalUrlsBlocked", [])
        assert not errs and not warns and not blocked, f"{name} failed: E={errs} W={warns} B={blocked}"
        assert "data:image/svg+xml;base64," in html_str, f"{name} did not embed SVG logo!"
        print(f"[PASS] VI-3 ({name}): 0 Error / 0 Warning / 0 External URLs")
        pngs.append(out_png)

    # Stitch 5-up showcase strip
    thumbs = []
    for p in pngs:
        im = Image.open(p).convert("RGB")
        im.thumbnail((420, 746), Image.Resampling.LANCZOS)
        thumbs.append(im)
    pad = 24
    wall = Image.new("RGB", (len(thumbs) * 420 + (len(thumbs) + 1) * pad, 746 + 2 * pad), (242, 244, 247))
    for idx, th in enumerate(thumbs):
        wall.paste(th, (pad + idx * (420 + pad), pad))
    wall_path = OUT / "brand_vi_7up_showcase.jpg"
    wall.save(wall_path, quality=90)
    print(f"\nALL BRAND VI OPT-IN TESTS PASSED (7/7)! Showcase -> {wall_path}")


if __name__ == "__main__":
    run_tests()
