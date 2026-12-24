#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""End-to-end verification for byd-poster-maker-v2 (canvas_tools + freeform Canvas Path)."""
import json
import subprocess
import sys
from pathlib import Path
from PIL import Image, ImageDraw

ROOT = Path(__file__).resolve().parents[1]
WORK = ROOT / "workspace" / "test_v2_canvas"


def run_tests():
    skill_bytes = (ROOT / "SKILL.md").stat().st_size
    print(f"SKILL.md size: {skill_bytes} bytes ({skill_bytes / 1024:.2f} KB)")
    assert skill_bytes < 7500, f"SKILL.md too large for host read budget: {skill_bytes}"
    skill_txt = (ROOT / "SKILL.md").read_text(encoding="utf-8")
    assert "name: byd-poster-maker-v2" in skill_txt
    assert "license: Proprietary" in skill_txt
    assert "read_image" in skill_txt and "text2img-drawer" in skill_txt
    assert "seedream-5-5" not in skill_txt and "read_file" not in skill_txt and "{{TOOL_" not in skill_txt

    # 1. list-heroes + --copy-sheet
    WORK.mkdir(parents=True, exist_ok=True)
    r_ls = json.loads(subprocess.check_output(
        [sys.executable, str(ROOT / "scripts/canvas_tools.py"), "list-heroes", "--scenario", "05_training_promo", "--copy-sheet", str(WORK)],
        text=True, encoding="utf-8"
    ))
    assert r_ls["count"] == len(r_ls["heroes"]) == 33
    assert [hero["id"] for hero in r_ls["heroes"]] == [f"sc05_{n:02d}" for n in range(1, 34)]
    assert "sheet_path" in r_ls and Path(r_ls["sheet_path"]).exists()
    hero_path = r_ls["heroes"][5]["path"]
    print(f"[PASS] list-heroes: {r_ls['count']} heroes + sheet copied to {Path(r_ls['sheet_path']).name}")

    # 1b. clean-image (watermark mask + white-bg + 640x640)
    raw_prize = WORK / "raw_prize.png"
    pim = Image.new("RGB", (512, 512), (244, 244, 244))
    pd = ImageDraw.Draw(pim)
    pd.ellipse((150, 150, 362, 362), fill=(220, 60, 50))
    pd.rectangle((370, 465, 505, 505), fill=(80, 80, 80))  # simulated AI watermark
    pim.save(raw_prize)
    cleaned_prize = WORK / "cleaned_prize.png"
    r_cl = json.loads(subprocess.check_output(
        [sys.executable, str(ROOT / "scripts/canvas_tools.py"), "clean-image", str(raw_prize), str(cleaned_prize), "--size", "640", "--white-bg"],
        text=True, encoding="utf-8"
    ))
    assert r_cl["width"] == 640 and r_cl["height"] == 640 and cleaned_prize.exists()
    with Image.open(cleaned_prize) as cim:
        # Bottom-right corner should now be pure white, not dark watermark
        assert cim.getpixel((620, 620)) == (255, 255, 255)
    print(f"[PASS] clean-image: 640x640 watermark masked & white-bg normalized in {r_cl['elapsedMs']}ms")

    # 2. palette
    r_pal = json.loads(subprocess.check_output(
        [sys.executable, str(ROOT / "scripts/canvas_tools.py"), "palette", hero_path],
        text=True, encoding="utf-8"
    ))
    assert "palette" in r_pal and "safe_text_zone" in r_pal and r_pal["hero_uri"].startswith("file:///")
    print(f"[PASS] palette: accent={r_pal['palette']['accent']}, safe_zone={r_pal['safe_text_zone']['best_zone']}")

    # 3. font-css
    font_css = subprocess.check_output(
        [sys.executable, str(ROOT / "scripts/canvas_tools.py"), "font-css"],
        text=True, encoding="utf-8"
    )
    assert "@font-face" in font_css and "--font-display" in font_css
    assert "SmileySans" in font_css and "YouSheBiaoTiHei" not in font_css and "BYDImpactDisplay" not in font_css
    assert "--font-impact: 'BYDEnterpriseSans'" in font_css
    print(f"[PASS] font-css: {len(font_css)} chars (SmileySans kept, YouSheBiaoTiHei removed)")

    # 4. qrcode
    qr_svg = subprocess.check_output(
        [sys.executable, str(ROOT / "scripts/canvas_tools.py"), "qrcode", "https://training.example.com/ai"],
        text=True, encoding="utf-8"
    )
    assert "<svg" in qr_svg and "shape-rendering" in qr_svg
    print(f"[PASS] qrcode: {len(qr_svg)} chars SVG")

    # 5. brand
    r_br = json.loads(subprocess.check_output(
        [sys.executable, str(ROOT / "scripts/canvas_tools.py"), "brand", "denza"],
        text=True, encoding="utf-8"
    ))
    assert r_br["logo_data_uri"].startswith("data:image/svg+xml;utf8,")
    print(f"[PASS] brand: {r_br['brand_id']} URL-encoded SVG ready")

    # 6. End-to-end Canvas Path training poster with lecturer portrait + curated hero + QR
    WORK.mkdir(parents=True, exist_ok=True)
    lect = WORK / "lecturer_demo.jpg"
    im = Image.new("RGB", (600, 600), (235, 240, 246))
    d = ImageDraw.Draw(im)
    d.ellipse((180, 90, 420, 330), fill=(190, 148, 120))
    d.rounded_rectangle((120, 340, 480, 590), radius=60, fill=(38, 66, 112))
    im.save(lect, quality=92)

    pal = r_pal["palette"]
    html = f"""<!DOCTYPE html><html lang="zh-CN"><head><meta charset="UTF-8"><title>AI 实战训练营</title>
<style>{font_css}
* {{ box-sizing:border-box; margin:0; padding:0; }}
body {{ background:#E5E7EB; }}
.poster-canvas {{ width:1080px; min-height:1920px; position:relative; overflow:hidden; background:{pal['bg']}; color:{pal['ink']}; display:flex; flex-direction:column; font-family:var(--font-sans); }}
</style></head><body>
<div class="poster-canvas">
  <div style="position:relative;height:660px;width:1080px;overflow:hidden;flex-shrink:0;">
    <img src="{r_pal['hero_uri']}" alt="Hero" style="position:absolute;inset:0;width:100%;height:100%;object-fit:cover;">
    <div style="position:absolute;inset:0;background:linear-gradient(to bottom,rgba(15,23,42,0.52) 0%,rgba(15,23,42,0.18) 55%,rgba(15,23,42,0.68) 100%);"></div>
    <div style="position:relative;z-index:2;padding:56px 64px;color:#FFFFFF;height:100%;display:flex;flex-direction:column;justify-content:space-between;">
      <div style="display:flex;justify-content:space-between;align-items:center;">
        <span data-slot="org_name" style="font-size:22px;font-weight:800;letter-spacing:0.08em;">工程技术培训中心</span>
        <span data-slot="kicker" style="font-family:var(--font-mono);font-size:16px;letter-spacing:0.2em;opacity:0.9;">AI WORKSHOP 2026</span>
      </div>
      <div>
        <h1 style="font-family:var(--font-display);font-size:92px;line-height:1.08;font-weight:900;margin-bottom:16px;">智能体实战训练营</h1>
        <p style="font-size:26px;opacity:0.92;">从业务需求到纯内网落地的全链路工程实践</p>
      </div>
    </div>
  </div>
  <div style="flex:1;padding:48px 64px;display:flex;flex-direction:column;gap:32px;justify-content:space-between;">
    <section style="display:grid;grid-template-columns:240px 1fr;gap:32px;align-items:center;background:{pal['surface']};border:1.5px solid {pal['border']};border-radius:22px;padding:28px;">
      <div style="width:240px;height:280px;border-radius:16px;overflow:hidden;border:2px solid {pal['accent']};">
        <img src="{lect.as_uri()}" alt="主讲讲师" style="width:100%;height:100%;object-fit:cover;object-position:center top;display:block;">
      </div>
      <div>
        <div style="font-size:16px;font-weight:800;color:{pal['accent']};letter-spacing:0.14em;margin-bottom:8px;">特邀主讲嘉宾</div>
        <h2 style="font-size:40px;font-weight:900;margin-bottom:10px;">张明远 · 首席架构师</h2>
        <p style="font-size:22px;line-height:1.6;color:{pal['muted']};">深耕企业级数据平台与智能体工程落地十年，主导多项集团级效率工具与自动化流水线建设。</p>
      </div>
    </section>
    <section style="display:grid;grid-template-columns:1fr 1fr;gap:22px;">
      <div style="background:{pal['surface']};border:1px solid {pal['border']};border-radius:18px;padding:26px;"><div style="font-size:24px;font-weight:900;color:{pal['accent']};margin-bottom:8px;">01 架构拆解</div><p style="font-size:20px;line-height:1.55;color:{pal['muted']};">剖析原子工具与客观校验器如何协同提升交付上限。</p></div>
      <div style="background:{pal['surface']};border:1px solid {pal['border']};border-radius:18px;padding:26px;"><div style="font-size:24px;font-weight:900;color:{pal['accent']};margin-bottom:8px;">02 现场实操</div><p style="font-size:20px;line-height:1.55;color:{pal['muted']};">真实业务场景演练，手把手完成纯内网部署验证。</p></div>
    </section>
    <footer style="background:#111827;color:#FFFFFF;border-radius:20px;padding:28px 36px;display:flex;justify-content:space-between;align-items:center;">
      <div>
        <div style="font-size:26px;font-weight:900;margin-bottom:8px;">时间：12月15日 14:00 - 17:00</div>
        <div style="font-size:20px;opacity:0.86;">地点：深圳坪山六角大楼 A 栋三楼报告厅</div>
      </div>
      <div style="background:#FFFFFF;padding:8px;border-radius:12px;width:116px;height:116px;">{qr_svg}</div>
    </footer>
  </div>
</div></body></html>"""

    hp = WORK / "poster_v1.html"
    png = WORK / "poster_v1.png"
    hp.write_text(html, encoding="utf-8")
    rep = json.loads(subprocess.check_output(
        [sys.executable, str(ROOT / "scripts/render_and_inspect.py"), str(hp), str(png), "--scale", "2", "--auto-long", "--jpg"],
        text=True, encoding="utf-8"
    ))
    assert rep["pass"] and rep["errorCount"] == 0 and rep["warnCount"] == 0 and not rep["externalUrlsBlocked"], rep
    assert rep["pngWidth"] == 2160 and rep["pngHeight"] >= 3840 and rep["elapsedMs"] > 0
    assert rep.get("jpgPath") and Path(rep["jpgPath"]).exists() and rep["jpgBytes"] < rep["pngBytes"]
    assert "张明远" in rep["renderedText"] and "智能体实战训练营" in rep["renderedText"]
    print(f"[PASS] E2E v2 Canvas Poster (lecturer + curated hero + QR): {rep['canvasWidth']}x{rep['canvasHeight']} (PNG {rep['pngWidth']}x{rep['pngHeight']}, JPG {rep['jpgBytes']//1024}KB) | 0 Error / 0 Warning")

    # 7. Verify data-allow-dup exemption + FONT_TOO_SMALL check
    dup_html = WORK / "test_guardrails_v2.html"
    dup_png = WORK / "test_guardrails_v2.png"
    dup_html.write_text("""<!DOCTYPE html><html lang="zh-CN"><head><meta charset="UTF-8"><style>
    * { box-sizing:border-box; margin:0; padding:0; }
    .poster-canvas { width:1080px; height:1440px; padding:64px; background:#fff; display:flex; flex-direction:column; gap:32px; }
    </style></head><body><div class="poster-canvas">
      <h1 style="font-size:80px;">趣味文体活动通知</h1>
      <div data-allow-dup="true" style="font-size:32px;">活动时间：18:00-19:30（无需报名现场参与）</div>
      <div data-allow-dup="true" style="font-size:32px;">活动时间：18:00-19:30（无需报名现场参与）</div>
      <div style="font-size:12px;">这是一行过小的蚂蚁字测试</div>
    </div></body></html>""", encoding="utf-8")
    rep2 = json.loads(subprocess.check_output(
        [sys.executable, str(ROOT / "scripts/render_and_inspect.py"), str(dup_html), str(dup_png), "--scale", "1"],
        text=True, encoding="utf-8"
    ))
    issue_types = [i["type"] for i in rep2["issues"]]
    assert "DUPLICATE_CONTENT_TEXT" not in issue_types, f"data-allow-dup failed: {rep2['issues']}"
    assert "FONT_TOO_SMALL" in issue_types, f"FONT_TOO_SMALL not triggered: {rep2['issues']}"
    print(f"[PASS] v2 guardrails: data-allow-dup exempted, FONT_TOO_SMALL caught ({issue_types})")

    # 8. Verify 12 mood palettes, 12 decoupled recipes (+ --copy-sheet), portrait-cutout, and WEAK_HIERARCHY / HOLLOW_CARD
    r_mp_ls = json.loads(subprocess.check_output(
        [sys.executable, str(ROOT / "scripts/canvas_tools.py"), "mood-palette", "--list", "--copy-sheet", str(WORK)],
        text=True, encoding="utf-8"
    ))
    assert r_mp_ls["count"] == 12 and r_mp_ls.get("sheet_path") and Path(r_mp_ls["sheet_path"]).exists()
    r_mp = json.loads(subprocess.check_output(
        [sys.executable, str(ROOT / "scripts/canvas_tools.py"), "mood-palette", "02_glacier_blue"],
        text=True, encoding="utf-8"
    ))
    assert r_mp["bg"] == "#F2F7FE" and "--badge-accent:" in r_mp["css_vars"]

    r_rec_ls = json.loads(subprocess.check_output(
        [sys.executable, str(ROOT / "scripts/canvas_tools.py"), "list-recipes", "--copy-sheet", str(WORK)],
        text=True, encoding="utf-8"
    ))
    assert r_rec_ls["count"] == 12 and r_rec_ls.get("sheet_path") and Path(r_rec_ls["sheet_path"]).exists()
    rec_html = subprocess.check_output(
        [sys.executable, str(ROOT / "scripts/canvas_tools.py"), "list-recipes", "--get", "02_lecturer_breakout_3_4"],
        text=True, encoding="utf-8"
    )
    assert "var(--bg)" in rec_html and "var(--accent)" in rec_html and "BYD" not in rec_html

    # portrait-cutout test on synthetic white-bg lecturer photo
    cut_out = WORK / "lecturer_cutout.png"
    r_pc = json.loads(subprocess.check_output(
        [sys.executable, str(ROOT / "scripts/canvas_tools.py"), "portrait-cutout", str(lect), str(cut_out)],
        text=True, encoding="utf-8"
    ))
    assert r_pc["cutout_applied"] is True and cut_out.exists()
    with Image.open(cut_out) as cim:
        assert cim.mode == "RGBA" and cim.getpixel((4, 4))[3] == 0

    # WEAK_HIERARCHY & HOLLOW_CARD judge test
    bad_html = WORK / "test_aesthetic_judge.html"
    bad_png = WORK / "test_aesthetic_judge.png"
    bad_html.write_text("""<!DOCTYPE html><html lang="zh-CN"><head><meta charset="UTF-8"><style>
    * { box-sizing:border-box; margin:0; padding:0; }
    .poster-canvas { width:1080px; height:1440px; padding:64px; background:#F8FAFC; display:flex; flex-direction:column; gap:36px; }
    </style></head><body><div class="poster-canvas">
      <h1 style="font-size:44px;">产品培训工作坊通知</h1>
      <p style="font-size:32px;">这是一段正文信息用于验证主次层级比例检查</p>
      <div class="speaker-card" style="width:940px;height:300px;background:#FFFFFF;border-radius:20px;padding:24px;">
        <div style="font-size:28px;">林舒然</div>
      </div>
    </div></body></html>""", encoding="utf-8")
    rep3 = json.loads(subprocess.check_output(
        [sys.executable, str(ROOT / "scripts/render_and_inspect.py"), str(bad_html), str(bad_png), "--scale", "1"],
        text=True, encoding="utf-8"
    ))
    types3 = [i["type"] for i in rep3["issues"]]
    assert "WEAK_HIERARCHY" in types3, f"WEAK_HIERARCHY not caught: {rep3['issues']}"
    assert "HOLLOW_CARD" in types3, f"HOLLOW_CARD not caught: {rep3['issues']}"
    print(f"[PASS] v2 visual upgrades: 12 mood palettes, 12 recipes, portrait-cutout ({r_pc['elapsedMs']}ms), WEAK_HIERARCHY & HOLLOW_CARD caught")

    # 9. Verify IMAGE_DISTORTED hard ERROR check (missing object-fit vs fixed with object-fit: cover)
    dist_html = WORK / "test_img_distorted.html"
    dist_png = WORK / "test_img_distorted.png"
    dist_html.write_text(f"""<!DOCTYPE html><html lang="zh-CN"><head><meta charset="UTF-8"><style>
    * {{ box-sizing:border-box; margin:0; padding:0; }}
    .poster-canvas {{ width:1080px; height:1440px; padding:64px; background:#F8FAFC; display:flex; flex-direction:column; gap:36px; }}
    </style></head><body><div class="poster-canvas">
      <h1 style="font-size:84px;">主讲讲师风采展示</h1>
      <img src="{lect.as_uri()}" alt="squished-portrait" style="width:280px;height:520px;border-radius:140px 140px 0 0;">
    </div></body></html>""", encoding="utf-8")
    p_dist = subprocess.run(
        [sys.executable, str(ROOT / "scripts/render_and_inspect.py"), str(dist_html), str(dist_png), "--scale", "1"],
        capture_output=True, text=True, encoding="utf-8"
    )
    rep_dist = json.loads(p_dist.stdout)
    assert p_dist.returncode == 2 and not rep_dist["pass"], f"IMAGE_DISTORTED should fail render: {rep_dist}"
    assert any(i["type"] == "IMAGE_DISTORTED" and i["severity"] == "ERROR" for i in rep_dist["issues"]), rep_dist["issues"]

    fixed_html = WORK / "test_img_fixed.html"
    fixed_png = WORK / "test_img_fixed.png"
    fixed_html.write_text(f"""<!DOCTYPE html><html lang="zh-CN"><head><meta charset="UTF-8"><style>
    * {{ box-sizing:border-box; margin:0; padding:0; }}
    .poster-canvas {{ width:1080px; height:1440px; padding:64px; background:#F8FAFC; display:flex; flex-direction:column; gap:36px; justify-content:space-between; }}
    </style></head><body><div class="poster-canvas">
      <h1 style="font-size:84px;">主讲讲师风采展示</h1>
      <img src="{lect.as_uri()}" alt="proper-portrait" style="width:280px;height:520px;border-radius:140px 140px 0 0;object-fit:cover;object-position:center 20%;">
      <div style="font-size:34px;">时间：2026年12月15日 15:00-16:00</div>
    </div></body></html>""", encoding="utf-8")
    rep_fixed = json.loads(subprocess.check_output(
        [sys.executable, str(ROOT / "scripts/render_and_inspect.py"), str(fixed_html), str(fixed_png), "--scale", "1"],
        text=True, encoding="utf-8"
    ))
    assert rep_fixed["pass"] and not any(i["type"] == "IMAGE_DISTORTED" for i in rep_fixed["issues"]), rep_fixed["issues"]
    print("[PASS] IMAGE_DISTORTED hard check: caught squished portrait (ERROR), passed with object-fit: cover")
    print("\nALL V2 CANVAS TOOLS & E2E TESTS PASSED!")


if __name__ == "__main__":
    run_tests()
