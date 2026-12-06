#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Unit tests for Step 1: Offline Renderer & 5D DOM / Chinese Orphan Wrap Inspector."""
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
from render_and_inspect import render_poster


def run_tests():
    with tempfile.TemporaryDirectory() as tmp:
        tmp_dir = Path(tmp)

        # Case 1: Clean valid poster -> PASS, 0 issues
        clean_html = tmp_dir / "clean.html"
        clean_html.write_text("""<!DOCTYPE html><html><head><style>
        body{margin:0;width:1080px;font-family:'Microsoft YaHei',sans-serif;}
        .poster-canvas{width:1080px;height:1920px;background:#070A12;color:#FFF;padding:60px;box-sizing:border-box;}
        h1{font-size:72px;margin:0 0 20px;} p{font-size:24px;}
        </style></head><body><div class="poster-canvas fixed-9-16">
        <h1>桌面智能体实战沙龙</h1><p>比亚迪大数据管理部出品</p>
        </div></body></html>""", encoding="utf-8")
        r1 = render_poster(clean_html, tmp_dir / "clean.png", scale=1)
        assert r1["pass"] and r1["issueCount"] == 0, f"Case 1 failed: {r1}"
        print("[PASS] Case 1: Clean poster -> 0 issues")

        # Case 2: External CDN leakage -> Blocked and pass=False
        cdn_html = tmp_dir / "cdn.html"
        cdn_html.write_text("""<!DOCTYPE html><html><head>
        <script src="https://cdn.tailwindcss.com"></script></head>
        <body><div class="poster-canvas fixed-9-16" style="width:1080px;height:1920px;"><h1>Test</h1></div></body></html>""",
                            encoding="utf-8")
        r2 = render_poster(cdn_html, tmp_dir / "cdn.png", scale=1)
        assert not r2["pass"] and len(r2["externalUrlsBlocked"]) == 1, f"Case 2 failed: {r2}"
        print("[PASS] Case 2: External CDN leakage detected ->", r2["externalUrlsBlocked"])

        # Case 3: Vertical overflow + auto-long recovery
        ov_html = tmp_dir / "overflow.html"
        ov_html.write_text("""<!DOCTYPE html><html><head><style>
        body{margin:0;width:1080px;} .poster-canvas{width:1080px;height:1920px;overflow:hidden;}
        .tall{height:2300px;background:#111;color:#fff;}
        </style></head><body><div class="poster-canvas fixed-9-16"><div class="tall">Overflow block</div></div></body></html>""",
                           encoding="utf-8")
        r3_strict = render_poster(ov_html, tmp_dir / "ov1.png", scale=1, auto_long=False)
        assert any(i["type"] == "CANVAS_VERTICAL_OVERFLOW" for i in r3_strict["issues"]), f"Case 3a failed: {r3_strict}"
        r3_auto = render_poster(ov_html, tmp_dir / "ov2.png", scale=1, auto_long=True)
        assert r3_auto["pass"] and r3_auto["autoExpandedToLong"] and r3_auto["canvasHeight"] >= 2300, f"Case 3b failed: {r3_auto}"
        print(f"[PASS] Case 3: Overflow detected ({r3_strict['scrollHeight']}px) & auto-long expanded to {r3_auto['canvasHeight']}px")

        # Case 4: Chinese single-character orphan wrap detection
        orphan_html = tmp_dir / "orphan.html"
        orphan_html.write_text("""<!DOCTYPE html><html><head><style>
        body{margin:0;width:1080px;font-family:'Microsoft YaHei',sans-serif;}
        .poster-canvas{width:1080px;height:1920px;padding:60px;box-sizing:border-box;}
        h1{width:540px;font-size:74px;line-height:1.1;margin:0;}
        </style></head><body><div class="poster-canvas fixed-9-16">
        <h1>全员实战培训沙龙</h1>
        </div></body></html>""", encoding="utf-8")
        r4 = render_poster(orphan_html, tmp_dir / "orphan.png", scale=1)
        assert any(i["type"] == "CHINESE_ORPHAN_WRAP" for i in r4["issues"]), f"Case 4 failed: {r4}"
        print("[PASS] Case 4: Chinese single-char orphan wrap detected ->", [i["detail"] for i in r4["issues"] if i["type"] == "CHINESE_ORPHAN_WRAP"])

    print("\nALL STEP 1 UNIT TESTS PASSED (4/4)!")


if __name__ == "__main__":
    run_tests()
