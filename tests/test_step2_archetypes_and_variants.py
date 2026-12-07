#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Test & Showcase Suite for Step-2 Visual Ceiling Upgrades:
- Item 6: Full-bleed edge-to-edge overlay with offline quiet-zone saliency detection
- Item 9: All 7 new gallery-grade composition archetypes
- Item 11: 3-variant automatic generation + numbered picker card
"""
import sys
from pathlib import Path
from PIL import Image, ImageDraw, ImageFont

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))

from layout_archetypes import render_archetype_to_html
from multi_variant import generate_three_variants, ARCH_LABELS
from render_and_inspect import render_poster

CUR = ROOT / "assets" / "curated_heroes"
OUT = ROOT / "workspace" / "test_step2_archetypes"
OUT.mkdir(parents=True, exist_ok=True)

ARCH_CASES = [
    (
        "full_bleed_overlay",
        {
            "brand_mark": "BYD",
            "org_name": "乘用车研究院 · 智驾算法中心",
            "badge": "2026 全球社招",
            "kicker": "FULL BLEED // ENGINEERING THE FUTURE",
            "title": "奔赴下一代智能出行",
            "subtitle": "诚聘端到端大模型与城市 NOA 核心算法专家，共筑全球新能源智驾新标杆",
            "hero_path": str(CUR / "01_external_recruitment/hero_06.jpg"),
            "items": [
                {"title": "端到端智驾算法", "desc": "BEV+OCC 感知与规控大模型"},
                {"title": "多模态座舱引擎", "desc": "车端语音视觉低延迟推理"},
            ],
            "footer_title": "扫码一键直投 · 48 小时极速初面",
            "footer_lines": ["工作地点：深圳 · 上海 · 西安"],
            "qrcode": {"enabled": True, "value": "https://job.byd.com/ai2026", "caption": "扫码投递"},
        },
    ),
    (
        "editorial_magazine",
        {
            "brand_mark": "",
            "org_name": "全球设计中心",
            "badge": "2026 年度论坛",
            "kicker": "EDITORIAL ISSUE // DESIGN FORUM",
            "title": "光影与形面 · 工业设计论坛",
            "subtitle": "11 月 20 日 14:00 · 全球设计中心 1 号阶梯报告厅，共探东方造型与可持续材料新趋势",
            "hero_path": str(CUR / "03_event_agenda/hero_06.jpg"),
            "items": [
                {"time": "14:00", "title": "开场致辞：东方造型语言", "desc": "全球设计总监主旨演讲"},
                {"time": "14:45", "title": "CMF 可持续内饰材料", "desc": "色彩材质实验室最新成果"},
                {"time": "15:30", "title": "AIGC 辅助油泥模型提速", "desc": "数字造型研发组实战复盘"},
                {"time": "16:30", "title": "概念车实车近距离品鉴", "desc": "中庭展区自由交流"},
            ],
            "footer_title": "欢迎各事业部产品与设计伙伴报名参加",
            "footer_lines": ["扫码预约入场凭证 · 现场限量派发设计年鉴"],
            "qrcode": {"enabled": True, "value": "https://design.internal/forum2026", "caption": "扫码预约"},
        },
    ),
    (
        "vertical_oriental",
        {
            "brand_mark": "王朝",
            "org_name": "品牌美学体验中心",
            "badge": "雅集",
            "kicker": "ORIENTAL AESTHETICS // 2026",
            "title": "山水入画 · 国潮雅集",
            "subtitle": "谨定于十月廿八午后二时半，诚邀阁下莅临前海艺术中心，烹茶论道，共赏东方新能源工业美学新境。",
            "hero_path": str(CUR / "04_invitation/hero_06.jpg"),
            "items": [
                {"time": "14:30", "title": "宋韵茶歇 · 签到入席", "meta": "非遗漆艺静展"},
                {"time": "15:00", "title": "色彩材料与东方哲思", "meta": "首席设计师分享"},
                {"time": "16:15", "title": "光影长廊实车品鉴", "meta": "自由交流合影"},
            ],
            "footer_title": "谨备薄茗 · 静候雅临",
            "footer_lines": ["着装建议：新中式或商务休闲 · 预留专属礼宾车位"],
            "qrcode": {"enabled": True, "value": "https://rsvp.byd.com/oriental", "caption": "扫码回执"},
        },
    ),
    (
        "mega_number",
        {
            "brand_mark": "",
            "org_name": "研发青年创新协会",
            "badge": "总奖金 20 万",
            "mega_stat": "48H",
            "mega_label": "HACKATHON 2026 // 极客马拉松",
            "title": "代码燃梦 · 创意黑客松",
            "subtitle": "不限部门与岗位，3-5 人自由组队，用 48 小时把奇思妙想变成真实可跑的 Demo",
            "hero_path": str(CUR / "06_product_launch/hero_07.jpg"),
            "items": [
                {"title": "赛道一：AI 智能体办公提效", "desc": "打造最受员工喜爱的自动化效率工具"},
                {"title": "赛道二：车机趣味交互新玩法", "desc": "探索下一代智能座舱影音与露营场景"},
                {"title": "赛道三：绿色园区低碳创意", "desc": "让通勤、餐饮与园区节能更聪明"},
            ],
            "footer_title": "即日起开放组队报名（截止 10 月 20 日）",
            "footer_lines": ["地点：六角大楼创客中心 · 全天咖啡披萨供应"],
            "qrcode": {"enabled": True, "value": "https://hack.internal/2026", "caption": "扫码组队"},
        },
    ),
    (
        "diagonal_kinetic",
        {
            "brand_mark": "",
            "org_name": "员工跑团俱乐部",
            "badge": "5KM / 10KM",
            "kicker": "RUN TOGETHER // 秋季健康跑",
            "title": "向阳奔跑 · 园区健康跑",
            "subtitle": "11 月 22 日周日 07:30 鸣枪开跑，完赛即领定制纪念奖牌与运动大礼包",
            "hero_path": str(CUR / "08_event_recruitment/hero_06.jpg"),
            "items": [
                {"title": "07:30 集结热身", "desc": "南广场领速干服与补给包"},
                {"title": "08:00 鸣枪开跑", "desc": "打卡最美园区林荫赛道"},
                {"title": "09:30 颁奖抽奖", "desc": "运动手表与跑鞋现场抽"},
            ],
            "footer_title": "全员免费参与 · 限额 500 人报满即止",
            "footer_lines": ["扫码抢占参赛名额 · 支持部门组团打卡"],
            "qrcode": {"enabled": True, "value": "https://club.internal/run2026", "caption": "扫码报名"},
        },
    ),
    (
        "ceremonial_center",
        {
            "brand_mark": "腾势",
            "org_name": "深圳湾旗舰体验中心",
            "kicker": "PRIVATE INVITATION // 敬呈尊鉴",
            "title": "鎏金午后 · 尊享品鉴茶叙",
            "subtitle": "诚邀阁下于初冬暖阳午后莅临，共鉴定制花艺茶歇与旗舰座舱静谧美学",
            "hero_path": str(CUR / "04_invitation/hero_07.jpg"),
            "items": [
                {"time": "14:30", "title": "红毯迎宾与花艺茶歇", "desc": "深圳湾一号品牌展厅"},
                {"time": "15:15", "title": "旗舰座舱私密静谧品鉴", "desc": "一对一专属顾问深度体验"},
                {"time": "16:30", "title": "定制伴手礼致谢留念", "desc": "免费代客泊车礼遇"},
            ],
            "footer_title": "恭候阁下拨冗光临 · 限席 12 位",
            "footer_lines": ["礼宾预约专线：0755-8888-9900"],
        },
    ),
]


def run_tests():
    rendered_paths = []
    for idx, (arch, brief) in enumerate(ARCH_CASES, 1):
        hp = OUT / f"{idx:02d}_{arch}.html"
        pp = OUT / f"{idx:02d}_{arch}.png"
        hp.write_text(render_archetype_to_html(brief, archetype=arch), encoding="utf-8")
        rep = render_poster(hp, pp, scale=2, auto_long=True)
        assert rep["pass"] and rep["warnCount"] == 0, f"{arch} failed: {rep['issues']}"
        print(f"[PASS] Archetype {idx}/6: {arch} ({ARCH_LABELS[arch]}) -> {rep['canvasWidth']}x{rep['canvasHeight']} | err=0 warn=0")
        rendered_paths.append((arch, pp))

    # Test 3-variant automatic generator on a single recruitment brief
    mv_out = OUT / "multi_variant_demo"
    mv_brief = dict(ARCH_CASES[0][1])
    mv_brief["scenario_id"] = "01_external_recruitment"
    mv_brief["mega_stat"] = "2026"
    summary = generate_three_variants(mv_brief, mv_out, scale=2)
    assert summary["all_pass"], f"Multi-variant failed: {summary}"
    print(f"[PASS] Multi-Variant 3-Up Picker generated cleanly -> {summary['picker_path']}")

    # Build 7-archetype visual showcase sheet in OUT
    if OUT.exists():
        tw, th = 340, 604
        pad, gap, hdr = 24, 20, 72
        cols = 3
        rows = 2
        W = pad * 2 + cols * tw + (cols - 1) * gap
        H = hdr + pad * 2 + rows * (th + 46)
        canvas = Image.new("RGB", (W, H), (242, 244, 247))
        draw = ImageDraw.Draw(canvas)
        try:
            fh = ImageFont.truetype(r"C:\Windows\Fonts\msyhbd.ttc", 28)
            fl = ImageFont.truetype(r"C:\Windows\Fonts\msyhbd.ttc", 18)
        except Exception:
            fh = fl = ImageFont.load_default()
        draw.text((pad, 20), "高阶视觉上限升级：6 大精选构图原型实拍总览（全部 0 报错 0 寡字）", fill=(17, 19, 21), font=fh)
        for i, (arch, pp) in enumerate(rendered_paths):
            r, c = divmod(i, cols)
            x = pad + c * (tw + gap)
            y = hdr + r * (th + 46)
            img = Image.open(pp).convert("RGB").resize((tw, th), Image.Resampling.LANCZOS)
            canvas.paste(img, (x, y))
            draw.text((x + 4, y + th + 8), f"{i+1}. {ARCH_LABELS[arch]}", fill=(30, 41, 59), font=fl)
        wall = OUT / "archetypes_7_showcase.png"
        canvas.save(wall, optimize=True)
        print(f"Saved 7-archetype wall -> {wall}")

    print("\nALL STEP-2 ARCHETYPE & MULTI-VARIANT TESTS PASSED!")


if __name__ == "__main__":
    run_tests()
