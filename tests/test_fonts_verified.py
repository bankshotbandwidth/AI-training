#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Playwright CDP / document.fonts Verification for All 6 Offline SIL OFL 1.1 Fonts.
Confirms:
  1. render_template.py no longer overrides --font-sans/--font-serif with OS fallback fonts.
  2. All 6 bundled fonts (SmileySans, NotoSansSC, NotoSerifSC, BarlowCondensed,
     LXGWWenKai, MaShanZheng) reach `status === 'loaded'` in document.fonts.
  3. Renders a clean 6-font visual specimen PNG for human inspection.
"""
import sys
from pathlib import Path
from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))

from font_loader import get_local_font_css, list_installed_fonts
from render_template import render_state_to_html
from render_and_inspect import find_local_browser

OUT = ROOT / "workspace" / "test_fonts"
OUT.mkdir(parents=True, exist_ok=True)


def run_tests():
    installed = list_installed_fonts()
    expected = {
        "BYDDisplayKinetic",
        "BYDEditorialSerif",
        "BYDEnterpriseSans",
        "BYDNumericDIN",
        "BYDWenKai",
        "BYDBrushCalligraphy",
        "BYDPlayfulRound",
        "BYDArtMincho",
    }
    assert expected.issubset(set(installed.keys())), f"Missing fonts: {expected - set(installed.keys())}"
    assert "BYDImpactDisplay" not in installed, f"YouSheBiaoTiHei should be removed: {installed}"
    font_css = get_local_font_css()
    assert "--font-impact: 'BYDEnterpriseSans'" in font_css, "Missing --font-impact compatibility fallback"
    print(f"[PASS] F-1: All 8 local WOFF2/TTF fonts detected (YouSheBiaoTiHei removed): {installed}")

    # 1. Verify render_template.py actually uses BYDEnterpriseSans (no :root override bug)
    rt_html = render_state_to_html({
        "scenario_id": "01_external_recruitment",
        "brand": {"brand_mark": "BYD", "org_name": "工程研究院"},
        "content": {
            "kicker": "FONT CHECK",
            "title": "奔赴下一代智能出行时代",
            "subtitle": "思源黑体与得意黑离线字体生效校验",
            "list_items": [{"title": "核心岗位", "desc": "验证正文思源黑体加载状态"}],
        },
        "qrcode": {"enabled": False},
    })
    rt_path = OUT / "render_template_font_check.html"
    rt_path.write_text(rt_html, encoding="utf-8")

    # 2. Build 6-font specimen page
    spec_html = f"""<!DOCTYPE html><html lang="zh-CN"><head><meta charset="UTF-8"><style>
    {get_local_font_css()}
    body {{ margin:0; padding:44px 56px; width:1080px; background:#F6F4EF; color:#14171A; font-family:var(--font-sans); box-sizing:border-box; }}
    .card {{ background:#FFFFFF; border:1px solid #DDD8CE; border-radius:16px; padding:22px 28px; margin-bottom:18px; }}
    .meta {{ font-family:var(--font-mono); font-size:14px; color:#D61F2C; font-weight:700; letter-spacing:0.12em; margin-bottom:8px; }}
    </style></head><body>
      <h2 style="margin:0 0 22px;font-size:28px;font-weight:900;">byd-poster-maker · 8 套免费商用离线字体实拍样张（全量 WOFF2/TTF）</h2>
      <div class="card"><div class="meta">01 // BYDDisplayKinetic — SmileySans 得意黑</div><div style="font-family:var(--font-display);font-size:52px;font-weight:900;">冬日活力 · 奔赴下一代智能出行</div></div>
      <div class="card"><div class="meta">02 // BYDEnterpriseSans — NotoSansSC 思源黑体（WOFF2 子集）</div><div style="font-family:var(--font-sans);font-size:42px;font-weight:900;">稳重现代企业级正文与标题排版 123456</div></div>
      <div class="card"><div class="meta">03 // BYDEditorialSerif — NotoSerifSC 思源宋体（WOFF2 子集）</div><div style="font-family:var(--font-serif);font-size:44px;font-weight:900;">光影与形面 · 东方豪华工业美学论坛</div></div>
      <div class="card"><div class="meta">04 // BYDWenKai — 霞鹜文楷 Medium（温润人文楷体）</div><div style="font-family:var(--font-kai);font-size:44px;font-weight:700;">清茗叙旧 · 以从容之姿共赏质感生活</div></div>
      <div class="card"><div class="meta">05 // BYDBrushCalligraphy — 马善政毛笔楷书（国潮书法）</div><div style="font-family:var(--font-brush);font-size:54px;">山水入画 · 国潮雅集盛典</div></div>
      <div class="card"><div class="meta">06 // BYDPlayfulRound — 站酷庆科黄油体（趣味派对圆体）</div><div style="font-family:var(--font-playful);font-size:50px;">下班去哪儿嗨 · 坪山趣味文体派对</div></div>
      <div class="card"><div class="meta">07 // BYDArtMincho — 汇文明朝体（复古书刊文艺宋体）</div><div style="font-family:var(--font-art-serif);font-size:46px;">风清气正 · 工业设计美学双年展</div></div>
      <div class="card"><div class="meta">08 // BYDNumericDIN — Barlow Condensed Bold（巨型数字锚点）</div><div style="font-family:var(--font-numeric);font-size:64px;font-weight:900;letter-spacing:0.04em;">2026 // 48H // 100% // V5.0</div></div>
    </body></html>"""
    spec_path = OUT / "fonts_6_specimen.html"
    spec_path.write_text(spec_html, encoding="utf-8")

    browser_exe = find_local_browser()
    with sync_playwright() as p:
        browser = p.chromium.launch(executable_path=browser_exe, headless=True)
        page = browser.new_page(viewport={"width": 1080, "height": 1400}, device_scale_factor=2)

        # Check render_template page
        page.goto(rt_path.resolve().as_uri(), wait_until="networkidle")
        page.evaluate("() => document.fonts.ready")
        rt_info = page.evaluate("""() => ({
            bodyFont: getComputedStyle(document.body).fontFamily,
            loaded: Array.from(document.fonts).filter(f => f.status === 'loaded').map(f => f.family.replace(/['"]/g, ''))
        })""")
        assert "BYDEnterpriseSans" in rt_info["bodyFont"], f"bodyFont override still broken: {rt_info}"
        assert "BYDEnterpriseSans" in rt_info["loaded"], f"BYDEnterpriseSans not loaded: {rt_info}"
        print(f"[PASS] F-2: render_template.py bodyFont={rt_info['bodyFont']} | loaded={sorted(set(rt_info['loaded']))}")

        # Check 6-font specimen page & capture PNG
        page.goto(spec_path.resolve().as_uri(), wait_until="networkidle")
        page.evaluate("() => document.fonts.ready")
        loaded_all = set(page.evaluate("() => Array.from(document.fonts).filter(f => f.status === 'loaded').map(f => f.family.replace(/['\"]/g, ''))"))
        missing = expected - loaded_all
        assert not missing, f"Fonts failed to load: {missing} (loaded={loaded_all})"
        png_out = OUT / "fonts_8_specimen.png"
        page.screenshot(path=str(png_out), full_page=True)
        browser.close()
        print(f"[PASS] F-3: All 8/8 fonts confirmed loaded via document.fonts -> {png_out}")

    print("\nALL FONT VERIFICATION TESTS PASSED (3/3)!")


if __name__ == "__main__":
    run_tests()
