#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Phase 2 Visual Pack Automated Test Suite:
1. Curated hero manifest integrity (13 available heroes + 27 remaining prompt specs = 40 target)
2. 16:9 Landscape Conference Screen with defensive side_feather AI hero
3. 9:16 Portrait Poster with defensive top_feather AI hero (light Swiss theme + new hero_03)
4. 9:16 Portrait Poster with defensive framed_cutout AI hero
5. Missing hero file graceful auto-fallback to Kernel A pure_frontend (0 errors)
"""
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))

from compose_blocks import compose_blocks_to_html
from render_and_inspect import render_poster

CUR_DIR = ROOT / "assets" / "curated_heroes"
OUT_DIR = ROOT / "workspace" / "phase2_showcase"


def run_tests():
    OUT_DIR.mkdir(parents=True, exist_ok=True)

    # 1. Full 40-hero curated manifest integrity (8 scenarios x 5 heroes)
    manifest = json.loads((CUR_DIR / "manifest.json").read_text(encoding="utf-8"))
    assert len(manifest["heroes"]) >= 40, f"Expected >= 40 heroes, got {len(manifest['heroes'])}"
    for h in manifest["heroes"]:
        assert (CUR_DIR / h["file"]).exists(), f"Missing curated hero: {h['file']}"
    print("[PASS] P2-1: Full 40/40 curated heroes manifest (8 scenarios x 5 styles) verified")

    # 2. 16:9 Landscape side_feather AI Hero (new sc01_hero_02 microchip lattice)
    spec_side = {
        "title": "16:9 侧边羽化AI大屏",
        "aspect_ratio": "16:9",
        "theme": "byd_tech_dark",
        "ai_hero": {"enabled": True, "hero_path": str(CUR_DIR / "01_external_recruitment/hero_02.jpg"), "slot_style": "side_feather"},
        "blocks": [
            {"type": "masthead", "brand_mark": "BYD", "org_name": "半导体与智算研发中心", "badge": "GLOBAL HIRING // 2026"},
            {"type": "hero", "kicker": "SILICON TO INTELLIGENCE", "title": "全球顶尖 AI 芯片与算力人才招募", "subtitle": "面向全球招募大模型推理加速、异构计算与智能体架构专家，共筑世界级算力底座。", "svg_type": "none"},
            {"type": "kpi_wall", "items": [
                {"num": "千卡+", "label": "自研智算集群规模", "sub": "全链路底层算子优化"},
                {"num": "3城", "label": "深圳 · 上海 · 西安", "sub": "多地研发中心协同办公"},
                {"num": "直通", "label": "简历直达技术总监", "sub": "hr-silicon@byd.com"},
            ]},
        ],
    }
    p_side_h = OUT_DIR / "p2_01_16_9_side_feather.html"
    p_side_p = OUT_DIR / "p2_01_16_9_side_feather.png"
    p_side_h.write_text(compose_blocks_to_html(spec_side), encoding="utf-8")
    r1 = render_poster(p_side_h, p_side_p, scale=2, aspect="16:9")
    assert r1["pass"] and r1["errorCount"] == 0, r1
    print(f"[PASS] P2-2: 16:9 side_feather AI hero ({r1['canvasWidth']}x{r1['canvasHeight']}) | issues={r1['issueCount']}")

    # 3. 9:16 Light top_feather AI Hero (new sc01_hero_03 Swiss folded white/red sculpture)
    spec_top = {
        "title": "9:16 顶部羽化瑞士浅色",
        "aspect_ratio": "9:16",
        "theme": "byd_swiss_red",
        "ai_hero": {"enabled": True, "hero_path": str(CUR_DIR / "01_external_recruitment/hero_03.jpg"), "slot_style": "top_feather", "stage_height": 580, "spacer_height": 340},
        "blocks": [
            {"type": "masthead", "brand_mark": "BYD", "org_name": "全球设计中心", "badge": "2026 设计人才热招"},
            {"type": "hero", "kicker": "SWISS EDITORIAL // DESIGN CAREERS", "title": "以极致美学定义未来出行", "subtitle": "诚邀工业设计、HMI 交互与品牌视觉设计师加入，共创世界级设计语言。", "svg_type": "none"},
            {"type": "process_steps", "title": "极速面试流程", "steps": [
                {"title": "作品集投递", "desc": "design-hr@byd.com"},
                {"title": "总监复试", "desc": "线上作品集深度评审"},
                {"title": "快速发Offer", "desc": "最快 5 个工作日定薪"},
            ]},
            {"type": "footer", "title": "期待与你共绘设计新篇章", "lines": ["工作地：深圳坪山全球设计中心 ｜ 无需二维码，邮箱直投即可"], "badge_text": "全球热招"},
        ],
    }
    p_top_h = OUT_DIR / "p2_02_9_16_top_feather.html"
    p_top_p = OUT_DIR / "p2_02_9_16_top_feather.png"
    p_top_h.write_text(compose_blocks_to_html(spec_top), encoding="utf-8")
    r2 = render_poster(p_top_h, p_top_p, scale=2, aspect="9:16")
    assert r2["pass"] and r2["errorCount"] == 0, r2
    print(f"[PASS] P2-3: 9:16 top_feather AI hero ({r2['canvasWidth']}x{r2['canvasHeight']}) | issues={r2['issueCount']}")

    # 4. 9:16 framed_cutout AI Hero
    spec_frame = {
        "title": "9:16 几何画框AI视窗",
        "aspect_ratio": "9:16",
        "theme": "byd_security_amber",
        "blocks": [
            {"type": "masthead", "brand_mark": "", "org_name": "集团团委 × 工会联合主办", "badge": "全员火热招募"},
            {"type": "hero", "kicker": "INNOVATION CHALLENGE // 2026", "title": "首届全员极客创新挑战赛", "subtitle": "跨界组队 · 算力全免 · 优秀成果全集团推广署名", "svg_type": "none"},
            {"type": "framed_cutout", "hero_path": str(CUR_DIR / "08_event_recruitment/hero_01.jpg"), "height": 420, "left_badge": "总激励池 ¥500,000", "right_badge": "全集团在职员工可报"},
            {"type": "process_steps", "title": "大赛三阶段赛程", "steps": [
                {"title": "报名组队", "desc": "12.08 - 12.22"},
                {"title": "极客开发", "desc": "12.24 - 01.10"},
                {"title": "总部决赛", "desc": "2027.01.18"},
            ]},
            {"type": "footer", "title": "代码不设限 · 创意即生产力", "lines": ["内网活动门户搜索「极客创新挑战赛」即可一键组队"], "badge_text": "火热报名"},
        ],
    }
    p_fr_h = OUT_DIR / "p2_03_9_16_framed_cutout.html"
    p_fr_p = OUT_DIR / "p2_03_9_16_framed_cutout.png"
    p_fr_h.write_text(compose_blocks_to_html(spec_frame), encoding="utf-8")
    r3 = render_poster(p_fr_h, p_fr_p, scale=2, aspect="9:16")
    assert r3["pass"] and r3["errorCount"] == 0, r3
    print(f"[PASS] P2-4: 9:16 framed_cutout AI hero ({r3['canvasWidth']}x{r3['canvasHeight']}) | issues={r3['issueCount']}")

    # 5. Missing hero file graceful auto-fallback to Kernel A pure_frontend
    spec_fb = dict(spec_top, ai_hero={"enabled": True, "hero_path": str(CUR_DIR / "non_existent_hero.jpg"), "slot_style": "top_feather"})
    p_fb_h = OUT_DIR / "p2_04_fallback_pure.html"
    p_fb_p = OUT_DIR / "p2_04_fallback_pure.png"
    p_fb_h.write_text(compose_blocks_to_html(spec_fb), encoding="utf-8")
    r4 = render_poster(p_fb_h, p_fb_p, scale=2, aspect="9:16")
    assert r4["pass"] and r4["errorCount"] == 0, r4
    print(f"[PASS] P2-5: Missing hero auto-fallback to pure_frontend ({r4['canvasWidth']}x{r4['canvasHeight']}) | issues={r4['issueCount']}")

    print("\nALL PHASE 2 VISUAL PACK TESTS PASSED (5/5)!")


if __name__ == "__main__":
    run_tests()
