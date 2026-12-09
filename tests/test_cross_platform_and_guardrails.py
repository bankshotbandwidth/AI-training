#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Regression test for brief-example.json, field compatibility, DUPLICATE_HEADER_TEXT, and cross-platform picker."""
import json
import sys
from pathlib import Path
from PIL import Image

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))

from layout_archetypes import render_archetype_to_html
from compose_blocks import compose_blocks_to_html
from render_and_inspect import render_poster
import multi_variant

OUT = ROOT / "workspace" / "_verify_guardrails"
OUT.mkdir(parents=True, exist_ok=True)


def test_brief_examples():
    ex = json.loads((ROOT / "references" / "brief-example.json").read_text(encoding="utf-8"))

    # 1. Archetype example
    arch_brief = ex["archetype_example"]
    arch_brief["hero_path"] = str((ROOT / arch_brief["hero_path"]).resolve())
    h1 = OUT / "ex_archetype.html"
    p1 = OUT / "ex_archetype.png"
    h1.write_text(render_archetype_to_html(arch_brief), encoding="utf-8")
    r1 = render_poster(h1, p1, scale=1, auto_long=False)
    assert r1["pass"] and r1["errorCount"] == 0, f"archetype_example failed: {r1}"
    print("[PASS] archetype_example rendered cleanly:", r1["canvasWidth"], "x", r1["canvasHeight"])

    # 2. Compose example
    comp_spec = ex["compose_example"]
    comp_spec["hero_path"] = str((ROOT / comp_spec["hero_path"]).resolve())
    h2 = OUT / "ex_compose.html"
    p2 = OUT / "ex_compose.png"
    h2.write_text(compose_blocks_to_html(comp_spec), encoding="utf-8")
    r2 = render_poster(h2, p2, scale=1, auto_long=True)
    assert r2["pass"] and r2["errorCount"] == 0, f"compose_example failed: {r2}"
    print("[PASS] compose_example rendered cleanly:", r2["canvasWidth"], "x", r2["canvasHeight"])


def test_legacy_field_compat():
    brief = {
        "archetype": "editorial_magazine",
        "hero_path": str((ROOT / "assets/curated_heroes/08_event_recruitment/hero_11.jpg").resolve()),
        "brand_mark": "BYD",
        "org_name": "深圳比亚迪工会",
        "kicker": "SPRING CLUB // 2026",
        "title": "春日环湖健康跑",
        "subtitle": "5 月 16 日燕子湖开跑",
        "list_items": [
            {"title": "活力集结", "desc": "领取号码布与补给包"},
            {"title": "5KM 畅跑", "desc": "沿湖绿道打卡补给站"},
        ],
        "footer": {
            "title": "5 月 10 日截止报名",
            "lines": ["企微工作台报名"],
        },
    }
    html_str = render_archetype_to_html(brief)
    assert "活力集结" in html_str and "5 月 10 日截止报名" in html_str and "企微工作台报名" in html_str
    print("[PASS] list_items & footer.lines backward compatibility verified")


def test_duplicate_header_detection():
    base = {
        "archetype": "editorial_magazine",
        "hero_path": str((ROOT / "assets/curated_heroes/08_event_recruitment/hero_11.jpg").resolve()),
        "title": "春日环湖健康跑",
        "subtitle": "5 月 16 日坪山燕子湖开跑",
        "items": [{"title": "活力集结", "desc": "领取补给包"}],
        "footer_title": "欢迎报名",
        "footer_lines": ["企微工作台报名"],
    }

    # Case A: org_name == kicker (reproduces internal agent bug)
    dup_a = dict(base, org_name="深圳比亚迪工会 × 人力资源处", kicker="深圳比亚迪工会 × 人力资源处")
    ha = OUT / "dup_a.html"
    ha.write_text(render_archetype_to_html(dup_a), encoding="utf-8")
    ra = render_poster(ha, OUT / "dup_a.png", scale=1)
    types_a = [i["type"] for i in ra["issues"]]
    assert not ra["pass"] and "DUPLICATE_HEADER_TEXT" in types_a, f"Expected DUPLICATE_HEADER_TEXT in Case A, got {ra}"
    print("[PASS] DUPLICATE_HEADER_TEXT caught org_name == kicker")

    # Case B: brand_mark == org_name
    dup_b = dict(base, brand_mark="深圳比亚迪工会", org_name="深圳比亚迪工会", kicker="SPRING RUN // 2026")
    hb = OUT / "dup_b.html"
    hb.write_text(render_archetype_to_html(dup_b), encoding="utf-8")
    rb = render_poster(hb, OUT / "dup_b.png", scale=1)
    types_b = [i["type"] for i in rb["issues"]]
    assert not rb["pass"] and "DUPLICATE_HEADER_TEXT" in types_b, f"Expected DUPLICATE_HEADER_TEXT in Case B, got {rb}"
    print("[PASS] DUPLICATE_HEADER_TEXT caught brand_mark == org_name")


def test_cross_platform_picker_and_html_fallback():
    ex = json.loads((ROOT / "references" / "brief-example.json").read_text(encoding="utf-8"))["archetype_example"]
    ex["hero_path"] = str((ROOT / ex["hero_path"]).resolve())

    # Normal run (uses Pillow CJK font on Windows)
    vdir = OUT / "variants_pil"
    summary = multi_variant.generate_three_variants(ex, vdir, hero_rows=2, scale=1)
    p_pil = Path(summary["picker_path"])
    assert p_pil.exists() and summary["all_pass"], f"PIL picker failed: {summary}"
    im_pil = Image.open(p_pil)
    print(f"[PASS] PIL 2x3 picker generated: {im_pil.size}")

    # Simulate Linux sandbox with NO OS TTF/TTC fonts -> force HTML/Playwright fallback
    orig_loader = multi_variant._load_cjk_pil_font
    try:
        multi_variant._load_cjk_pil_font = lambda size, bold=False: None
        vdir_html = OUT / "variants_html_fallback"
        summary_html = multi_variant.generate_three_variants(ex, vdir_html, hero_rows=2, scale=1)
        p_html = Path(summary_html["picker_path"])
        assert p_html.exists() and summary_html["all_pass"], f"HTML fallback picker failed: {summary_html}"
        im_html = Image.open(p_html)
        assert im_html.size == im_pil.size, f"Size mismatch: HTML {im_html.size} vs PIL {im_pil.size}"
        print(f"[PASS] HTML/Playwright Linux-fallback 2x3 picker generated: {im_html.size}")
    finally:
        multi_variant._load_cjk_pil_font = orig_loader


def test_verifier_upgrades_and_failfast():
    # 1. manifest.json: all 120 heroes have slot_style
    mf = json.loads((ROOT / "assets" / "curated_heroes" / "manifest.json").read_text(encoding="utf-8"))
    missing = [h.get("id") for h in mf["heroes"] if "slot_style" not in h]
    assert not missing, f"Heroes missing slot_style: {missing}"
    print(f"[PASS] manifest.json schema complete: {len(mf['heroes'])}/120 heroes have slot_style")

    # 2. MISSING_ASSET caught on non-existent hero_path (archetype & compose) + float scale + renderedText
    bad_arch = {
        "archetype": "editorial_magazine",
        "title": "缺失图片硬检测试",
        "hero_path": str(OUT / "does_not_exist_12345.jpg"),
        "items": [{"title": "测试条目一", "desc": "验证缺失图片必须报错"}],
    }
    h_bad = OUT / "missing_asset_arch.html"
    h_bad.write_text(render_archetype_to_html(bad_arch), encoding="utf-8")
    r_bad = render_poster(h_bad, OUT / "missing_asset_arch.png", scale=1.5)
    types_bad = [i["type"] for i in r_bad["issues"]]
    assert not r_bad["pass"] and "MISSING_ASSET" in types_bad, f"Expected MISSING_ASSET, got {r_bad}"
    assert "缺失图片硬检测试" in r_bad.get("renderedText", ""), "renderedText missing title!"
    print("[PASS] MISSING_ASSET + float scale=1.5 + renderedText verified")

    # 3. DUPLICATE_CONTENT_TEXT caught on repeated content across blocks
    dup_spec = {
        "engine": "compose",
        "aspect_ratio": "9:16",
        "title": "跨块重复内容硬检测试",
        "blocks": [
            {"type": "hero", "title": "跨块重复内容硬检测试", "subtitle": "验证正文重复条目告警"},
            {
                "type": "timeline",
                "title": "活动议程",
                "items": [
                    {"time": "09:00", "title": "主题分享：企业级智能体落地最佳实践与复盘", "desc": "详细介绍架构演进"},
                    {"time": "10:00", "title": "主题分享：企业级智能体落地最佳实践与复盘", "desc": "另一段说明"},
                ],
            },
            {"type": "footer", "title": "活动说明", "lines": ["地点：六角大楼 A 栋报告厅"]},
        ],
    }
    h_dup = OUT / "dup_content.html"
    h_dup.write_text(compose_blocks_to_html(dup_spec), encoding="utf-8")
    r_dup = render_poster(h_dup, OUT / "dup_content.png", scale=1)
    assert any(i["type"] == "DUPLICATE_CONTENT_TEXT" for i in r_dup["issues"]), f"Expected DUPLICATE_CONTENT_TEXT, got {r_dup['issues']}"
    print("[PASS] DUPLICATE_CONTENT_TEXT caught repeated info item")

    # 4. multi_variant rejects compose-style brief
    try:
        multi_variant.generate_three_variants(dup_spec, OUT / "should_fail_mv", hero_rows=2, scale=1)
        raise AssertionError("Expected ValueError for compose brief in multi_variant")
    except ValueError as exc:
        assert "compose" in str(exc).lower()
    print("[PASS] multi_variant fail-fast rejected compose-style brief")


if __name__ == "__main__":
    test_brief_examples()
    test_legacy_field_compat()
    test_duplicate_header_detection()
    test_cross_platform_picker_and_html_fallback()
    test_verifier_upgrades_and_failfast()
    print("\nALL GUARDRAIL & CROSS-PLATFORM TESTS PASSED!")
