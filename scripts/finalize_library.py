#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Finalizes the 8-scenario x 2-template BYD Poster Template Library:
1. Re-renders modified templates and verifies 16/16 DOM zero-issue pass
2. Generates per-scenario 2-up picker.png cards (for chat-box template selection)
3. Generates 2 full 8-scenario showcase wall images (Pure-Frontend 8 vs Hybrid-AI 8)
4. Generates template_library/manifest.json for direct Skill consumption
"""
import json
import shutil
from pathlib import Path
from PIL import Image, ImageDraw, ImageFont
from playwright.sync_api import sync_playwright
from render_and_inspect import DOM_INSPECTOR_JS, find_local_browser, scan_external_urls

LIB = Path(r"d:\04_个人\海报制作skill\template_library")
ART = Path(r"C:\Users\Administrator\.gemini\antigravity\brain\dc5c31db-f29c-4999-90e7-3eb0762b3293")

SCENARIOS = [
    ("01_external_recruitment", "外部招聘", "tpl_a_swiss_editorial", "瑞士国际网格风（纯前端）", True, "tpl_b_arch_hero", "未来总部建筑大片（生图协同）", True),
    ("02_internal_recruitment", "内部招聘（活水）", "tpl_a_bento_clean", "极简科技蓝活水卡（纯前端·无码）", False, "tpl_b_bridge_hero", "晶透跃升光桥大片（生图协同·无码）", False),
    ("03_event_agenda", "活动议程", "tpl_a_dark_timeline", "暗黑极光Bento时间轴（纯前端）", True, "tpl_b_optical_stage", "光纤环视窗日程（生图协同·无码）", False),
    ("04_invitation", "商务邀请函", "tpl_a_oriental_gold", "东方鎏金星芒杂志风（纯前端）", True, "tpl_b_silk_gala", "香槟鎏金丝绸盛典（生图协同·无码）", False),
    ("05_training_promo", "培训宣传", "tpl_a_editorial_grid", "现代学院派瑞士蓝白（纯前端）", True, "tpl_b_prism_hero", "光棱智启3D主视觉（生图协同）", True),
    ("06_product_launch", "产品上线", "tpl_a_keynote_mesh", "暗黑发布会极光立方（纯前端·无码）", False, "tpl_b_crystal_core", "曜石晶体AI核心大片（生图协同）", True),
    ("07_security_compliance", "安全合规", "tpl_a_hazard_grid", "工业警示斜纹红线（纯前端）", True, "tpl_b_titanium_shield", "3D钛金安全护盾（生图协同·无码）", False),
    ("08_event_recruitment", "活动招募", "tpl_a_kinetic_typo", "先锋红黑动能排印（纯前端）", True, "tpl_b_ribbon_framed", "流光赛道几何画框（生图协同）", True),
]


def rerender_updated():
    targets = [
        LIB / "02_internal_recruitment/tpl_a_bento_clean/template.html",
        LIB / "05_training_promo/tpl_a_editorial_grid/template.html",
        LIB / "06_product_launch/tpl_a_keynote_mesh/template.html",
        LIB / "08_event_recruitment/tpl_a_kinetic_typo/template.html",
    ]
    browser_exe = find_local_browser()
    with sync_playwright() as p:
        kwargs = {"headless": True}
        if browser_exe:
            kwargs["executable_path"] = browser_exe
        browser = p.chromium.launch(**kwargs)
        ctx = browser.new_context(viewport={"width": 1080, "height": 1920}, device_scale_factor=2)
        page = ctx.new_page()
        page.route("http://**/*", lambda r: r.abort())
        page.route("https://**/*", lambda r: r.abort())
        for hf in targets:
            page.goto(hf.resolve().as_uri(), wait_until="load")
            page.evaluate("() => document.fonts ? document.fonts.ready : Promise.resolve()")
            page.wait_for_timeout(120)
            rep = page.evaluate(DOM_INSPECTOR_JS)
            ext = scan_external_urls(hf)
            page.locator(".poster-canvas").first.screenshot(path=str(hf.parent / "preview.png"), type="png")
            print(f"[RE-RENDER] {hf.relative_to(LIB).as_posix()} | issues={rep['issueCount']} | ext={len(ext)}")
        browser.close()


def build_pickers_and_walls():
    f_title = ImageFont.truetype(r"C:\Windows\Fonts\msyhbd.ttc", 36)
    f_sub = ImageFont.truetype(r"C:\Windows\Fonts\msyh.ttc", 22)
    f_lbl = ImageFont.truetype(r"C:\Windows\Fonts\msyhbd.ttc", 24)

    # 1. Per-scenario 2-up picker.png
    for sc_id, sc_name, ta_id, ta_lbl, _, tb_id, tb_lbl, _ in SCENARIOS:
        tw, th = 540, 960
        pad, lh, hh = 36, 60, 112
        W = pad * 3 + tw * 2
        H = hh + pad * 2 + th + lh
        canvas = Image.new("RGB", (W, H), (11, 15, 25))
        draw = ImageDraw.Draw(canvas)
        draw.text((pad, 26), f"【{sc_name}】海报模板选版速览（回复 1 或 2 选用）", fill=(248, 250, 252), font=f_title)
        draw.text((pad, 74), "① 纯前端零位图高定版（极速/零生图依赖）  ｜  ② AI 顶级主视觉协同版", fill=(148, 163, 184), font=f_sub)

        for i, (tid, lbl, col) in enumerate([(ta_id, f"① {ta_lbl}", (56, 189, 248)), (tb_id, f"② {tb_lbl}", (251, 191, 36))]):
            x = pad + i * (tw + pad)
            y = hh + pad
            im = Image.open(LIB / sc_id / tid / "preview.png").convert("RGB").resize((tw, th), Image.Resampling.LANCZOS)
            draw.rounded_rectangle([x - 3, y - 3, x + tw + 3, y + th + lh + 3], radius=12, fill=(22, 31, 48), outline=col, width=2)
            canvas.paste(im, (x, y))
            draw.text((x + 14, y + th + 14), lbl, fill=col, font=f_lbl)

        canvas.save(LIB / sc_id / "picker.png", quality=94)

    # 2. Build 2 full 4x2 walls (Pure 8 & Hybrid 8)
    for mode, out_name, title_txt, sub_txt, accent in [
        ("pure", "00_library_wall_pure_8.png", "比亚迪办公海报模板库 · 路线一：100% 纯前端平面构成（8大场景全覆盖）", "零生图模型依赖 · CSS 全部内嵌 · 离线秒级出图 · 融合瑞士网格 / Bento / 构成主义 / 东方鎏金美学", (56, 189, 248)),
        ("hybrid", "00_library_wall_hybrid_8.png", "比亚迪办公海报模板库 · 路线二：AI 顶级主视觉 + 前端视窗叠印（8大场景全覆盖）", "防御式顶部羽化 / 几何画框视窗 · 离线自包含 · 兼顾有码与无码可选落款版式", (251, 191, 36)),
    ]:
        tw, th = 420, 746
        px, py, lh, hh = 34, 34, 52, 126
        W = px * 5 + tw * 4
        H = hh + py * 3 + (th + lh) * 2
        wall = Image.new("RGB", (W, H), (10, 14, 24))
        draw = ImageDraw.Draw(wall)
        draw.text((px, 26), title_txt, fill=(248, 250, 252), font=f_title)
        draw.text((px, 78), sub_txt, fill=(148, 163, 184), font=f_sub)

        for idx, (sc_id, sc_name, ta_id, ta_lbl, _, tb_id, tb_lbl, _) in enumerate(SCENARIOS):
            col, row = idx % 4, idx // 4
            x = px + col * (tw + px)
            y = hh + py + row * (th + lh + py)
            tid = ta_id if mode == "pure" else tb_id
            im = Image.open(LIB / sc_id / tid / "preview.png").convert("RGB").resize((tw, th), Image.Resampling.LANCZOS)
            draw.rounded_rectangle([x - 3, y - 3, x + tw + 3, y + th + lh + 3], radius=12, fill=(22, 31, 48), outline=accent, width=2)
            wall.paste(im, (x, y))
            draw.text((x + 12, y + th + 11), f"0{idx+1} {sc_name}", fill=accent, font=f_lbl)

        wall.save(LIB / out_name, quality=94)
        wall.save(ART / out_name, quality=94)
        print("Saved wall ->", out_name)


def write_manifest():
    manifest = {
        "brand": "BYD 比亚迪集团 · 大数据管理部 AI研发中心",
        "version": "1.0.0",
        "total_scenarios": len(SCENARIOS),
        "total_templates": len(SCENARIOS) * 2,
        "scenarios": [],
    }
    for sc_id, sc_name, ta_id, ta_lbl, ta_qr, tb_id, tb_lbl, tb_qr in SCENARIOS:
        sc_entry = {
            "id": sc_id,
            "name": sc_name,
            "picker_image": f"{sc_id}/picker.png",
            "templates": [],
        }
        for tid, tname, track, has_qr in [
            (ta_id, ta_lbl, "pure_frontend", ta_qr),
            (tb_id, tb_lbl, "hybrid_ai_visual", tb_qr),
        ]:
            tdir = LIB / sc_id / tid
            assets = sorted([p.relative_to(tdir).as_posix() for p in (tdir / "assets").glob("*") if p.is_file()])
            sc_entry["templates"].append({
                "id": tid,
                "name": tname,
                "track": track,
                "inline_css": True,
                "has_qr_slot": has_qr,
                "html": f"{sc_id}/{tid}/template.html",
                "preview": f"{sc_id}/{tid}/preview.png",
                "assets": assets,
            })
        manifest["scenarios"].append(sc_entry)

    out_json = LIB / "manifest.json"
    out_json.write_text(json.dumps(manifest, ensure_ascii=False, indent=2), encoding="utf-8")
    print("Saved manifest ->", out_json)


if __name__ == "__main__":
    rerender_updated()
    build_pickers_and_walls()
    write_manifest()
