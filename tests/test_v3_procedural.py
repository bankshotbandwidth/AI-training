#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Comprehensive verification for `byd-poster-maker-v3` offline procedural graphics (charts + studio backdrops)."""
import json
import subprocess
import sys
from pathlib import Path
from PIL import Image

ROOT = Path(__file__).resolve().parents[1]
WORK = ROOT / "workspace" / "test_v3_procedural"


def run_tests():
    WORK.mkdir(parents=True, exist_ok=True)

    # 1. SKILL.md v3 metadata & budget gate
    skill_bytes = (ROOT / "SKILL.md").stat().st_size
    assert skill_bytes < 7500, f"SKILL.md exceeded 7500 bytes: {skill_bytes}"
    skill_txt = (ROOT / "SKILL.md").read_text(encoding="utf-8")
    assert "name: byd-poster-maker-v3" in skill_txt
    assert "license: Proprietary" in skill_txt
    assert "chart --type" in skill_txt and "gen-hero" in skill_txt
    assert "read_image" in skill_txt and "text2img-drawer" in skill_txt
    assert "seedream-5-5" not in skill_txt and "read_file" not in skill_txt and "{{TOOL_" not in skill_txt
    print(f"[PASS] V3-1: SKILL.md verified ({skill_bytes} bytes < 7500B)")

    # 2. All 5 procedural hero styles across portrait, landscape, square & banner aspects + light/dark moods
    hero_cases = [
        ("aurora_silk", "02_glacier_blue", "9:16", (1080, 1920), ".png"),
        ("glass_prism", "01_crisp_gallery", "3:4", (1080, 1440), ".png"),
        ("ink_wash", "09_oriental_celadon", "16:9", (1920, 1080), ".jpg"),
        ("topo_grid", "11_aurora_cyan", "1:1", (1080, 1080), ".png"),
        ("festive_bokeh", "08_warm_terracotta", "2.35:1", (1800, 766), ".jpg"),
    ]
    hero_uris = {}
    for st, mood, asp, (ew, eh), ext in hero_cases:
        out_p = WORK / f"hero_{st}{ext}"
        res = json.loads(subprocess.check_output(
            [sys.executable, str(ROOT / "scripts/canvas_tools.py"), "gen-hero", str(out_p), "--style", st, "--mood", mood, "--aspect", asp],
            text=True, encoding="utf-8",
        ))
        assert res["width"] == ew and res["height"] == eh and out_p.exists(), res
        assert res["elapsedMs"] < 2500, f"Procedural hero too slow: {res}"
        with Image.open(out_p) as im:
            assert im.size == (ew, eh)
        hero_uris[st] = res["uri"]
        print(f"[PASS] V3-2 ({st}): {ew}x{eh} {mood} in {res['elapsedMs']}ms")

    # 3. Fail-fast on unknown mood ID (must NOT silently fall back to glacier blue)
    bad = subprocess.run(
        [sys.executable, str(ROOT / "scripts/canvas_tools.py"), "gen-hero", str(WORK / "bad.png"), "--mood", "99_nonexistent"],
        capture_output=True, text=True, encoding="utf-8",
    )
    assert bad.returncode != 0 and "Unknown mood palette" in bad.stderr, f"Expected fail-fast on bad mood: {bad}"
    print("[PASS] V3-3: Unknown --mood rejected fail-fast")

    # 4. All 4 chart types (inline stdout + JSON file input + --output .svg mode + light/dark)
    donut_items = [
        {"label": "落地效果与业务价值", "value": 30},
        {"label": "闭环完整度", "value": 25},
        {"label": "可感知改善", "value": 20},
        {"label": "复用与推广价值", "value": 20},
        {"label": "安全合规", "value": 5},
    ]
    donut_file = WORK / "donut.json"
    donut_file.write_text(json.dumps(donut_items, ensure_ascii=False), encoding="utf-8")
    donut_svg = subprocess.check_output(
        [sys.executable, str(ROOT / "scripts/canvas_tools.py"), "chart", "--type", "donut", "--data", str(donut_file), "--title", "评审标准", "--center-value", "100%", "--mood", "02_glacier_blue", "--uid", "t1"],
        text=True, encoding="utf-8",
    )
    assert "<svg" in donut_svg and "落地效果与业务价值" in donut_svg and "30%" in donut_svg

    bar_svg_path = WORK / "bar_chart.svg"
    bar_meta = json.loads(subprocess.check_output(
        [sys.executable, str(ROOT / "scripts/canvas_tools.py"), "chart", "--type", "bar",
         "--data", json.dumps([{"label": "研发中心", "value": 94.5}, {"label": "制造事业部", "value": 86.2}], ensure_ascii=False),
         "--title", "提效达成率", "--mood", "11_aurora_cyan", "--uid", "t2", "-o", str(bar_svg_path)],
        text=True, encoding="utf-8",
    ))
    assert bar_svg_path.exists() and bar_meta["items"] == 2
    bar_svg = bar_svg_path.read_text(encoding="utf-8")

    kpi_svg = subprocess.check_output(
        [sys.executable, str(ROOT / "scripts/canvas_tools.py"), "chart", "--type", "kpi",
         "--data", json.dumps([{"label": "上线率", "value": 98.5}, {"label": "满意度", "value": 96}], ensure_ascii=False),
         "--mood", "11_aurora_cyan", "--uid", "t3"],
        text=True, encoding="utf-8",
    )
    assert "<svg" in kpi_svg and "98.5%" in kpi_svg

    radar_svg = subprocess.check_output(
        [sys.executable, str(ROOT / "scripts/canvas_tools.py"), "chart", "--type", "radar",
         "--data", json.dumps([
             {"label": "业务价值", "value": 92},
             {"label": "工程闭环", "value": 88},
             {"label": "响应速度", "value": 95},
             {"label": "安全合规", "value": 98},
         ], ensure_ascii=False),
         "--title", "能力模型", "--mood", "02_glacier_blue", "--uid", "t4"],
        text=True, encoding="utf-8",
    )
    assert "<svg" in radar_svg and "polygon" in radar_svg
    print("[PASS] V3-4: All 4 precision vector SVG chart types verified (donut/bar/kpi/radar)")

    # 5. End-to-end V3 poster render at @2x with procedural hero + donut + radar + DOM judge (0 Error / 0 Warning / 0 external URLs)
    font_css = subprocess.check_output([sys.executable, str(ROOT / "scripts/canvas_tools.py"), "font-css"], text=True, encoding="utf-8")
    pal = json.loads(subprocess.check_output([sys.executable, str(ROOT / "scripts/canvas_tools.py"), "mood-palette", "02_glacier_blue"], text=True, encoding="utf-8"))
    html = f"""<!DOCTYPE html><html lang="zh-CN"><head><meta charset="UTF-8"><style>
{font_css}
{pal['css_vars']}
* {{ box-sizing:border-box; margin:0; padding:0; }}
.poster-canvas {{ width:1080px; height:1920px; position:relative; overflow:hidden; background:var(--bg); color:var(--ink); font-family:var(--font-sans); display:flex; flex-direction:column; }}
.hero-bg {{ position:absolute; inset:0; width:100%; height:100%; object-fit:cover; }}
.inner {{ position:relative; z-index:2; flex:1; padding:60px 58px 56px; display:flex; flex-direction:column; justify-content:space-between; gap:24px; }}
.badge {{ display:inline-block; background:var(--badge-accent); color:#fff; font-size:26px; font-weight:800; padding:10px 26px; border-radius:999px; }}
.h1 {{ font-size:84px; font-weight:900; line-height:1.1; margin-top:18px; }}
.card {{ background:rgba(255,255,255,0.92); border:1.5px solid var(--border); border-radius:24px; padding:26px 28px; }}
.foot {{ background:var(--ink); color:#fff; border-radius:20px; padding:26px 34px; display:flex; justify-content:space-between; align-items:center; font-size:30px; font-weight:800; }}
</style></head><body><div class="poster-canvas">
  <img class="hero-bg" src="{hero_uris['aurora_silk']}" alt="Procedural Silk">
  <div class="inner">
    <div><span class="badge" data-slot="kicker">V3 离线程序化海报验证</span><h1 class="h1">AI 效能大赛评审标准</h1></div>
    <section class="card">{donut_svg}</section>
    <section class="card">{radar_svg}</section>
    <footer class="foot"><span>2026年12月28日截止提交</span><span>纯内网零外链</span></footer>
  </div>
</div></body></html>"""
    hp = WORK / "v3_e2e_poster.html"
    png = WORK / "v3_e2e_poster.png"
    hp.write_text(html, encoding="utf-8")
    rep = json.loads(subprocess.check_output(
        [sys.executable, str(ROOT / "scripts/render_and_inspect.py"), str(hp), str(png), "--scale", "2", "--jpg"],
        text=True, encoding="utf-8",
    ))
    assert rep["pass"] and rep["errorCount"] == 0 and rep["warnCount"] == 0 and not rep["externalUrlsBlocked"], rep
    assert rep["pngWidth"] == 2160 and rep["pngHeight"] == 3840 and Path(rep["jpgPath"]).exists()
    print(f"[PASS] V3-5: E2E V3 Poster @2x ({rep['pngWidth']}x{rep['pngHeight']}, JPG {rep['jpgBytes']//1024}KB) | 0 Error / 0 Warning / 0 External URLs")
    print("\nALL V3 PROCEDURAL GRAPHICS TESTS PASSED (5/5)!")


if __name__ == "__main__":
    run_tests()
