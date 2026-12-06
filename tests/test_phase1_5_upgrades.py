#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Phase 1.5 Comprehensive Test Suite:
1. Local display font loader & CSS variable injection
2. All 5 enterprise aspect ratios (9:16, 3:4, 16:9, 1:1, 2.35:1)
3. Complex 9-block Composable Lego Poster (auto_long, multi-BU neutral, QR-free, SVG bar chart, comparison, guest wall, process steps, quote)
"""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))

from font_loader import get_local_font_css, list_installed_fonts
from compose_blocks import compose_blocks_to_html
from render_and_inspect import render_poster

OUT_DIR = ROOT / "workspace" / "phase1_5_showcase"


def run_tests():
    OUT_DIR.mkdir(parents=True, exist_ok=True)

    # 1. Verify font_loader returns valid CSS variables with zero external URLs
    fcss = get_local_font_css()
    assert "--font-display:" in fcss and "http://" not in fcss and "https://" not in fcss
    print("[PASS] 1.5-1: Local font_loader CSS generated cleanly | installed:", list_installed_fonts())

    # 2. Test 16:9 Conference Screen Welcome Page (1920x1080)
    spec_16_9 = {
        "title": "乘用车研究院技术峰会欢迎屏",
        "aspect_ratio": "16:9",
        "theme": "byd_tech_dark",
        "watermark": "2026",
        "blocks": [
            {"type": "masthead", "brand_mark": "BYD", "org_name": "乘用车研究院 · 整车智能化中心", "badge": "ANNUAL TECH SUMMIT // 16:9"},
            {"type": "hero", "kicker": "WELCOME TO SHENZHEN HEADQUARTERS", "title": "2026 智能座舱与大模型融合峰会", "subtitle": "热烈欢迎各事业部专家与研发同仁莅临坪山总部六角大楼 3F 第一国际报告厅", "svg_type": "cube"},
            {"type": "kpi_wall", "items": [
                {"num": "12位", "label": "首席技术专家分享", "sub": "覆盖座舱、智驾与端侧推理"},
                {"num": "38个", "label": "跨事业部联动团队", "sub": "研产供销全链路协同"},
                {"num": "14:00", "label": "大会正式开幕时间", "sub": "请提前15分钟扫码签到入座"},
            ]},
        ],
    }
    p_16_9_html = OUT_DIR / "01_aspect_16_9_screen.html"
    p_16_9_png = OUT_DIR / "01_aspect_16_9_screen.png"
    p_16_9_html.write_text(compose_blocks_to_html(spec_16_9), encoding="utf-8")
    r_16_9 = render_poster(p_16_9_html, p_16_9_png, scale=2, aspect="16:9")
    assert r_16_9["pass"] and r_16_9["canvasWidth"] == 1920 and r_16_9["canvasHeight"] == 1080, r_16_9
    print(f"[PASS] 1.5-2: 16:9 Conference Screen ({r_16_9['canvasWidth']}x{r_16_9['canvasHeight']}) | issues={r_16_9['issueCount']}")

    # 3. Test 2.35:1 WeChat Official Account Header Banner (1800x766)
    spec_235 = {
        "title": "公众号头图横幅",
        "aspect_ratio": "2.35:1",
        "theme": "byd_swiss_red",
        "watermark": "NEW",
        "blocks": [
            {"type": "masthead", "brand_mark": "", "org_name": "弗迪动力 · 研发效能组", "badge": "技术专栏 · 第 18 期"},
            {"type": "hero", "kicker": "ENGINEERING EXCELLENCE // 2026", "title": "电驱仿真提速 400% 的实战复盘", "subtitle": "从传统串行脚本到 AI 智能体自动化流水线，一文看懂一线工程师如何重构研发效率。", "svg_type": "orbital"},
        ],
    }
    p_235_html = OUT_DIR / "02_aspect_235_1_wechat_banner.html"
    p_235_png = OUT_DIR / "02_aspect_235_1_wechat_banner.png"
    p_235_html.write_text(compose_blocks_to_html(spec_235), encoding="utf-8")
    r_235 = render_poster(p_235_html, p_235_png, scale=2, aspect="2.35:1")
    assert r_235["pass"] and r_235["canvasWidth"] == 1800 and r_235["canvasHeight"] == 766, r_235
    print(f"[PASS] 1.5-3: 2.35:1 WeChat Banner ({r_235['canvasWidth']}x{r_235['canvasHeight']}) | issues={r_235['issueCount']}")

    # 4. Test 1:1 Square Notice Card (1080x1080) & 3:4 Social Card (1080x1440)
    spec_1_1 = {
        "title": "方图通知",
        "aspect_ratio": "1:1",
        "theme": "byd_green_esg",
        "blocks": [
            {"type": "masthead", "brand_mark": "", "org_name": "园区行政服务部", "badge": "绿色办公倡议"},
            {"type": "hero", "kicker": "GREEN CAMPUS // 2026", "title": "为地球降温 1℃", "subtitle": "下班随手关灯 · 优先电子流 · 绿色班车通勤", "svg_type": "none"},
            {"type": "kpi_wall", "items": [
                {"num": "-32%", "label": "园区办公能耗降幅", "sub": "2026 年度累计节电"},
                {"num": "100%", "label": "新能源通勤班车", "sub": "全园区零碳接驳"},
            ]},
            {"type": "footer", "title": "从工位点滴做起 · 共建零碳园区", "lines": ["行政服务热线：88-20001"], "badge_text": "全员同行"},
        ],
    }
    p_1_1_html = OUT_DIR / "03_aspect_1_1_square.html"
    p_1_1_png = OUT_DIR / "03_aspect_1_1_square.png"
    p_1_1_html.write_text(compose_blocks_to_html(spec_1_1), encoding="utf-8")
    r_1_1 = render_poster(p_1_1_html, p_1_1_png, scale=2, aspect="1:1")
    assert r_1_1["pass"] and r_1_1["canvasWidth"] == 1080 and r_1_1["canvasHeight"] == 1080, r_1_1
    print(f"[PASS] 1.5-4: 1:1 Square Card ({r_1_1['canvasWidth']}x{r_1_1['canvasHeight']}) | issues={r_1_1['issueCount']}")

    spec_3_4 = dict(spec_1_1, aspect_ratio="3:4", theme="byd_ceremony_gold")
    p_3_4_html = OUT_DIR / "04_aspect_3_4_social.html"
    p_3_4_png = OUT_DIR / "04_aspect_3_4_social.png"
    p_3_4_html.write_text(compose_blocks_to_html(spec_3_4), encoding="utf-8")
    r_3_4 = render_poster(p_3_4_html, p_3_4_png, scale=2, aspect="3:4")
    assert r_3_4["pass"] and r_3_4["canvasWidth"] == 1080 and r_3_4["canvasHeight"] == 1440, r_3_4
    print(f"[PASS] 1.5-5: 3:4 Social Card ({r_3_4['canvasWidth']}x{r_3_4['canvasHeight']}) | issues={r_3_4['issueCount']}")

    # 5. Complex 9-Block Composed Lego Long Poster (Multi-BU Neutral: 腾势产品规划部)
    spec_lego = {
        "title": "复杂积木组合复盘长图",
        "aspect_ratio": "9:16",
        "auto_long": True,
        "theme": "byd_tech_dark",
        "watermark": "Q4",
        "blocks": [
            {"type": "masthead", "brand_mark": "DENZA", "org_name": "腾势汽车 · 数字化运营部", "badge": "Q4 数字化复盘战报"},
            {"type": "hero", "kicker": "DIGITAL TRANSFORMATION REVIEW // 2026", "title": "智能办公提效全景复盘", "subtitle": "一图看懂第四季度全员 AI 办公落地成果、对比收益与下季度推进路径", "svg_type": "cube"},
            {"type": "kpi_wall", "items": [
                {"num": "4.8×", "label": "文档处理提速", "sub": "较 Q3 提升 140%"},
                {"num": "96.2%", "label": "员工满意度", "sub": "覆盖 18 个核心科室"},
                {"num": "0起", "label": "数据外泄事件", "sub": "纯内网安全闭环"},
            ]},
            {"type": "svg_bar_chart", "title": "各高频办公场景提效幅度对比", "unit": "%", "bars": [
                {"label": "宣传海报排版", "value": 92, "max_value": 100, "highlight": True},
                {"label": "会议纪要提炼", "value": 85, "max_value": 100, "highlight": True},
                {"label": "周报与数据汇总", "value": 76, "max_value": 100},
                {"label": "多语种资料翻译", "value": 68, "max_value": 100},
            ]},
            {"type": "comparison", "left_title": "传统人工办公模式", "left_items": ["海报排期等待 2~3 天", "百页文档人工通读耗时 4 小时", "跨部门经验难以沉淀复用"], "right_title": "桌面智能体 Skill 模式", "right_items": ["一句话 10 秒内高清直出", "长文档 30 秒精准溯源提炼", "SOP 沉淀为 Skill 全员共享"]},
            {"type": "guest_wall", "title": "本季度 AI 效能标杆导师", "guests": [
                {"name": "林致远", "role": "首席架构师", "org": "智能座舱组"},
                {"name": "周敏华", "role": "效能负责人", "org": "用户运营中心"},
                {"name": "王凯旋", "role": "资深工程师", "org": "质量大数据组"},
            ]},
            {"type": "process_steps", "title": "2027 Q1 部门推进三步走", "steps": [
                {"title": "全员装机", "desc": "软件管家一键覆盖全体员工"},
                {"title": "场景共建", "desc": "沉淀 10 个科室专属 Skill"},
                {"title": "标杆推广", "desc": "月度评选效能先锋团队"},
            ]},
            {"type": "quote_callout", "quote": "工具的价值不在于炫技，而在于让每一位一线同事每天省出一小时做更有创造力的事。", "author": "腾势数字化运营部 · 年度复盘寄语"},
            {"type": "footer", "title": "腾势汽车数字化运营部出品", "lines": ["内部交流材料 · 欢迎通过企微「数字化效能群」反馈新 Skill 需求"], "badge_text": "2026 Q4"},
        ],
    }
    p_lego_html = OUT_DIR / "05_lego_9block_complex_long.html"
    p_lego_png = OUT_DIR / "05_lego_9block_complex_long.png"
    p_lego_html.write_text(compose_blocks_to_html(spec_lego), encoding="utf-8")
    r_lego = render_poster(p_lego_html, p_lego_png, scale=2, auto_long=True)
    assert r_lego["pass"] and r_lego["errorCount"] == 0, r_lego
    assert "大数据管理部" not in p_lego_html.read_text(encoding="utf-8")
    print(f"[PASS] 1.5-6: 9-Block Complex Lego Long Poster ({r_lego['canvasWidth']}x{r_lego['canvasHeight']}) | issues={r_lego['issueCount']}")

    print("\nALL PHASE 1.5 TESTS PASSED (6/6)!")


if __name__ == "__main__":
    run_tests()
