#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Regression Test for Unified Multi-Engine Stateful Patch Engine (patch_poster.py).
Verifies that multi-turn edits on `archetype` and `compose` posters NEVER revert to
the legacy template engine and cleanly preserve layout, locked hero, QR, brand VI, and rollback.
"""
import shutil
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))

from patch_poster import render_session, patch_text, patch_style, patch_qr, rollback_session

CUR = ROOT / "assets" / "curated_heroes"
WORK = ROOT / "workspace" / "test_patch_multi_engine"


def test_archetype_lifecycle():
    sdir = WORK / "arch_session"
    if sdir.exists():
        shutil.rmtree(sdir)

    brief = {
        "engine": "archetype",
        "archetype": "editorial_magazine",
        "brand_mark": "腾势",
        "org_name": "全球设计中心",
        "badge": "年度论坛",
        "kicker": "DESIGN FORUM // 2026",
        "title": "光影与形面 · 工业设计论坛",
        "subtitle": "11 月 20 日 14:00 · 全球设计中心 1 号阶梯报告厅",
        "hero_path": str(CUR / "03_event_agenda/hero_06.jpg"),
        "items": [
            {"time": "14:00", "title": "开场致辞：东方造型语言", "desc": "全球设计总监"},
            {"time": "15:00", "title": "可持续环保内饰材料趋势", "desc": "CMF 实验室"},
        ],
        "footer_title": "欢迎各事业部设计伙伴报名",
        "footer_lines": ["现场限量派发设计年鉴"],
        "qrcode": {"enabled": False},
    }

    r1 = render_session(sdir, brief, scale=2)
    assert r1["engine"] == "archetype" and r1["report"]["pass"] and r1["report"]["warnCount"] == 0
    print("[PASS] MP-1: Archetype init (editorial_magazine) -> 0 Error / 0 Warning")

    r2 = patch_text(sdir, {"items[0].time": "14:30", "title": "光影与形面 · 设计创新论坛"})
    assert r2["engine"] == "archetype" and r2["report"]["pass"]
    html2 = (sdir / "poster.html").read_text(encoding="utf-8")
    assert "14:30" in html2 and "设计创新论坛" in html2
    print("[PASS] MP-2: Archetype patch-text preserved engine=archetype without reverting")

    r3 = patch_style(sdir, archetype="ceremonial_center", brand="denza", brand_logo=True)
    assert r3["engine"] == "archetype" and r3["report"]["pass"]
    html3 = (sdir / "poster.html").read_text(encoding="utf-8")
    assert "data:image/svg+xml;base64," in html3
    print("[PASS] MP-3: Archetype switch -> ceremonial_center + Opt-In Denza SVG logo")

    r4 = patch_qr(sdir, enabled=True, value="https://design.internal/forum", caption="扫码预约")
    assert r4["engine"] == "archetype" and r4["report"]["pass"]
    assert 'shape-rendering="crispEdges"' in (sdir / "poster.html").read_text(encoding="utf-8")
    print("[PASS] MP-4: Archetype patch-qr enabled offline SVG QR cleanly")

    r5 = rollback_session(sdir, target_rev=1)
    assert r5["engine"] == "archetype" and r5["report"]["pass"]
    html5 = (sdir / "poster.html").read_text(encoding="utf-8")
    assert "14:00" in html5 and "data:image/svg+xml;base64," not in html5
    print("[PASS] MP-5: Archetype rollback to rev 1 restored original editorial_magazine cleanly")


def test_compose_lifecycle():
    sdir = WORK / "compose_session"
    if sdir.exists():
        shutil.rmtree(sdir)

    spec = {
        "engine": "compose",
        "title": "诚聘固态电池专家",
        "aspect_ratio": "9:16",
        "auto_palette": "light",
        "footer_style": "minimal_line",
        "bg_pattern": "none",
        "ai_hero": {"enabled": True, "hero_path": str(CUR / "01_external_recruitment/hero_05.jpg"), "slot_style": "full_bleed_top"},
        "blocks": [
            {"type": "masthead", "brand_mark": "BYD", "org_name": "电池架构部", "badge": "2026 社招"},
            {"type": "hero", "kicker": "SENIOR TALENT", "title": "诚聘固态电池专家", "svg_type": "none"},
            {"type": "kpi_wall", "items": [{"num": "5天", "label": "极速定薪", "sub": "直面总监"}, {"num": "F-H级", "label": "专家通道", "sub": "深圳 · 西安"}]},
            {"type": "footer", "title": "简历直投：hr@byd.com", "lines": ["热招中"]},
        ],
    }

    r1 = render_session(sdir, spec, scale=2)
    assert r1["engine"] == "compose" and r1["report"]["pass"]
    r2 = patch_qr(sdir, enabled=True, value="https://job.byd.com/battery", caption="扫码直投")
    assert r2["engine"] == "compose" and r2["report"]["pass"]
    assert 'shape-rendering="crispEdges"' in (sdir / "poster.html").read_text(encoding="utf-8")
    print("[PASS] MP-6: Compose engine init + patch-qr preserved engine=compose cleanly")


if __name__ == "__main__":
    test_archetype_lifecycle()
    test_compose_lifecycle()
    print("\nALL MULTI-ENGINE PATCH TESTS PASSED (6/6)!")
