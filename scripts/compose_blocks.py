#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Phase 1.5 Composable 10-Block Lego Poster Engine (Multi-Aspect, 100% Offline, Multi-BU Neutral).
Supports 5 Enterprise Aspect Ratios:
  - 9:16   (1080x1920) Phone poster / auto-long
  - 3:4    (1080x1440) Social / Xiaohongshu card
  - 16:9   (1920x1080) Conference screen / Live cover (auto landscape layout)
  - 1:1    (1080x1080) Square notice / Moments grid
  - 2.35:1 (1800x766)  WeChat Official Account header / Intranet Banner
Supports 10 Composable Lego Information Blocks:
  masthead, hero, kpi_wall, guest_wall, timeline, comparison,
  process_steps, quote_callout, svg_bar_chart, footer
"""
import argparse
import html as html_lib
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from font_loader import get_local_font_css
from make_qrcode import generate_qr_svg
from color_extractor import extract_palette_from_image
from brand_vi import get_brand_palette, render_brand_mark_html

if __package__:
    from .canvas_facts import ASPECT_PRESETS
else:
    from canvas_facts import ASPECT_PRESETS

ASPECT_DIMS = {k:(w,h,w>h) for k,(w,h) in ASPECT_PRESETS.items()}

THEMES = {
    "byd_swiss_red": {
        "dark": False, "bg": "#F3F1EC", "surface": "#FFFFFF", "ink": "#111315",
        "muted": "#4B5058", "accent": "#D61F2C", "accent2": "#111315",
        "border": "#D8D4CB", "grid": "rgba(17,19,21,0.055)", "wm": "rgba(17,19,21,0.06)",
    },
    "byd_tech_dark": {
        "dark": True, "bg": "#070B14", "surface": "rgba(16,24,43,0.86)", "ink": "#F8FAFC",
        "muted": "#94A3B8", "accent": "#00E5FF", "accent2": "#3B82F6",
        "border": "rgba(56,189,248,0.22)", "grid": "rgba(148,163,184,0.055)", "wm": "rgba(56,189,248,0.075)",
    },
    "byd_security_amber": {
        "dark": True, "bg": "#0B1320", "surface": "#131F33", "ink": "#F8FAFC",
        "muted": "#B6C2D4", "accent": "#FFB800", "accent2": "#EF4444",
        "border": "#263854", "grid": "rgba(255,184,0,0.05)", "wm": "rgba(255,184,0,0.07)",
    },
    "byd_ceremony_gold": {
        "dark": True, "bg": "#0E0D0B", "surface": "rgba(229,195,132,0.055)", "ink": "#F5EFE6",
        "muted": "#C4B9A5", "accent": "#E5C384", "accent2": "#B88E4A",
        "border": "rgba(229,195,132,0.28)", "grid": "rgba(229,195,132,0.035)", "wm": "rgba(229,195,132,0.06)",
    },
    "byd_green_esg": {
        "dark": True, "bg": "#071A14", "surface": "rgba(12,42,33,0.82)", "ink": "#ECFDF5",
        "muted": "#A7F3D0", "accent": "#10B981", "accent2": "#34D399",
        "border": "rgba(16,185,129,0.28)", "grid": "rgba(16,185,129,0.05)", "wm": "rgba(16,185,129,0.07)",
    },
}


def esc(v) -> str:
    return html_lib.escape(str(v or ""), quote=True)


def _btn_ink(accent: str) -> str:
    return "#0B1320" if accent.upper() in ("#FFB800", "#00E5FF", "#E5C384", "#38BDF8", "#10B981", "#34D399") else "#FFFFFF"


def _svg_art(kind: str, accent: str, accent2: str, size: int = 220) -> str:
    if kind == "none":
        return ""
    if kind == "cube":
        return f"""<svg width="{size}" height="{size}" viewBox="0 0 248 248" xmlns="http://www.w3.org/2000/svg">
          <circle cx="124" cy="124" r="112" fill="none" stroke="{accent}" stroke-width="1.5" opacity="0.28"/>
          <polygon points="124,28 208,76 124,124 40,76" fill="{accent}" opacity="0.28" stroke="{accent}" stroke-width="2"/>
          <polygon points="40,76 124,124 124,220 40,172" fill="{accent2}" opacity="0.25" stroke="{accent}" stroke-width="1.8"/>
          <polygon points="208,76 124,124 124,220 208,172" fill="{accent}" opacity="0.16" stroke="{accent}" stroke-width="1.8"/>
          <circle cx="124" cy="124" r="18" fill="{accent}"/>
        </svg>"""
    if kind == "starburst":
        return f"""<svg width="{size}" height="{size}" viewBox="0 0 210 210" xmlns="http://www.w3.org/2000/svg">
          <circle cx="105" cy="105" r="90" fill="none" stroke="{accent}" stroke-width="1.4" opacity="0.65"/>
          <circle cx="105" cy="105" r="64" fill="none" stroke="{accent}" stroke-width="1.2" stroke-dasharray="5 5" opacity="0.55"/>
          <polygon points="105,28 121,89 182,105 121,121 105,182 89,121 28,105 89,89" fill="{accent}"/>
          <circle cx="105" cy="105" r="10" fill="#0E0D0B"/>
        </svg>"""
    return f"""<svg width="{size}" height="{size}" viewBox="0 0 260 260" xmlns="http://www.w3.org/2000/svg">
      <circle cx="130" cy="130" r="116" fill="none" stroke="{accent}" stroke-width="2" opacity="0.35"/>
      <circle cx="130" cy="130" r="84" fill="none" stroke="{accent}" stroke-width="2" stroke-dasharray="8 8"/>
      <path d="M130 14 A116 116 0 0 1 246 130 L130 130 Z" fill="{accent}" opacity="0.88"/>
      <circle cx="130" cy="130" r="38" fill="{accent2}"/><circle cx="130" cy="130" r="14" fill="#FFFFFF"/>
    </svg>"""


def render_block(blk: dict, t: dict, is_landscape: bool, compact: bool) -> str:
    btype = blk.get("type")
    accent, accent2, ink, muted, surf, bd = t["accent"], t["accent2"], t["ink"], t["muted"], t["surface"], t["border"]

    if btype == "masthead":
        bm_raw = str(blk.get("brand_mark", "") or "")
        org = esc(blk.get("org_name", ""))
        badge = esc(blk.get("badge", ""))
        use_logo = bool(blk.get("use_brand_logo") if "use_brand_logo" in blk else t.get("_use_brand_logo", False))
        brand_id = blk.get("brand_id") or t.get("_brand_id")
        left = []
        bm_html = render_brand_mark_html(
            bm_raw,
            accent=accent,
            dark_bg=bool(t.get("dark")),
            use_brand_logo=use_logo,
            brand_id=brand_id,
            text_font_css="var(--font-numeric)",
            text_size_px=32,
        )
        if bm_html:
            left.append(f'<span data-slot="brand_mark" style="display:inline-flex;align-items:center;">{bm_html}</span>')
        if bm_html and org:
            left.append(f'<span style="width:2px;height:22px;background:{bd};"></span>')
        if org:
            left.append(f'<span data-slot="org_name" style="font-size:20px;font-weight:800;color:{ink};">{org}</span>')
        right = f'<span style="background:{accent};color:{_btn_ink(accent)};font-family:var(--font-mono);font-size:16px;font-weight:800;padding:8px 18px;border-radius:6px;letter-spacing:0.1em;">{badge}</span>' if badge else ""
        if not left and not right:
            return ""
        return f'<header style="position:relative;z-index:5;display:flex;justify-content:space-between;align-items:center;padding-bottom:18px;border-bottom:2px solid {bd};"><div style="display:flex;align-items:center;gap:14px;">{"".join(left)}</div>{right}</header>'

    if btype == "hero":
        kicker = esc(blk.get("kicker", ""))
        raw_title = str(blk.get("title", ""))
        title = esc(raw_title)
        hl = str(blk.get("title_highlight", "") or "").strip()
        if hl and esc(hl) in title:
            title = title.replace(esc(hl), f'<span style="color:{accent};">{esc(hl)}</span>', 1)
        sub = esc(blk.get("subtitle", ""))
        svg_kind = blk.get("svg_type", "orbital")
        units = sum(1.0 if ord(c) > 127 else 0.55 for c in raw_title)
        if compact:
            h1_sz = 92 if units <= 8 else (78 if units <= 12 else 66)
        elif is_landscape:
            h1_sz = 104 if units <= 10 else (88 if units <= 15 else 76)
        else:
            if svg_kind != "none":
                h1_sz = 94 if units <= 7 else (80 if units <= 10.5 else (68 if units <= 14 else 60))
            else:
                h1_sz = 124 if units <= 7 else (106 if units <= 10.5 else (90 if units <= 14.5 else 78))
        art = _svg_art(svg_kind, accent, accent2, size=190 if compact else 220)
        tf_map = {
            "serif": "var(--font-serif)",
            "sans": "var(--font-sans)",
            "display": "var(--font-display)",
            "kai": "var(--font-kai)",
            "brush": "var(--font-brush)",
            "impact": "var(--font-impact)",
            "playful": "var(--font-playful)",
            "art_serif": "var(--font-art-serif)",
        }
        h1_font = tf_map.get(str(blk.get("title_font", "")).lower(), "var(--font-display)")
        h1_style = f"font-family:{h1_font};font-size:{h1_sz}px;font-weight:900;line-height:1.06;letter-spacing:-0.02em;text-wrap:balance;font-feature-settings:'palt' 1,'kern' 1;color:{ink};margin-bottom:18px;"
        if art:
            return f"""<section style="position:relative;z-index:5;display:grid;grid-template-columns:1.45fr 0.55fr;gap:24px;align-items:center;padding:{'10px 0' if compact else '14px 0'};">
              <div>
                {f'<div data-slot="kicker" style="font-family:var(--font-mono);font-size:15px;font-weight:700;letter-spacing:0.26em;color:{accent};opacity:0.86;margin-bottom:12px;">{kicker}</div>' if kicker else ''}
                <h1 style="{h1_style}">{title}</h1>
                {f'<p style="font-size:{20 if compact else 23}px;line-height:1.58;color:{muted};">{sub}</p>' if sub else ''}
              </div>
              <div style="display:flex;justify-content:flex-end;">{art}</div>
            </section>"""
        return f"""<section style="position:relative;z-index:5;padding:{'8px 0' if compact else '12px 0'};">
          {f'<div data-slot="kicker" style="font-family:var(--font-mono);font-size:15px;font-weight:700;letter-spacing:0.26em;color:{accent};opacity:0.86;margin-bottom:12px;">{kicker}</div>' if kicker else ''}
          <h1 style="{h1_style}">{title}</h1>
          {f'<p style="font-size:{20 if compact else 23}px;line-height:1.58;color:{muted};">{sub}</p>' if sub else ''}
        </section>"""

    if btype == "kpi_wall":
        items = blk.get("items") or []
        cols = min(4, max(2, len(items)))
        cells = "".join(
            f'<div style="background:{surf};border:1.5px solid {bd};border-top:4px solid {accent};border-radius:14px;padding:22px 24px;">'
            f'<div style="font-family:var(--font-numeric);font-variant-numeric:tabular-nums;font-size:{54 if compact else 72}px;font-weight:900;line-height:1;color:{accent};margin-bottom:10px;">{esc(it.get("num", it.get("value","")))}</div>'
            f'<div style="font-size:21px;font-weight:800;color:{ink};margin-bottom:5px;">{esc(it.get("label",""))}</div>'
            f'<div style="font-size:16.5px;color:{muted};">{esc(it.get("sub", it.get("note","")))}</div></div>'
            for it in items
        )
        return f'<section style="position:relative;z-index:5;display:grid;grid-template-columns:repeat({cols},1fr);gap:18px;">{cells}</section>'

    if btype == "guest_wall":
        guests = blk.get("guests") or []
        cols = min(4, max(2, len(guests)))
        cards = []
        for g in guests:
            name = esc(g.get("name", ""))
            photo = g.get("photo_path")
            if photo:
                flt = "filter:grayscale(100%) contrast(1.12);" if g.get("monochrome") else ""
                avatar = f'<img src="{esc(photo)}" alt="{name}" style="width:82px;height:82px;border-radius:50%;object-fit:cover;border:2.5px solid {accent};{flt}">'
            else:
                initial = esc((g.get("name") or "专")[:1])
                avatar = f'<div style="width:76px;height:76px;border-radius:50%;background:{accent};color:{_btn_ink(accent)};display:flex;align-items:center;justify-content:center;font-size:32px;font-weight:900;flex-shrink:0;">{initial}</div>'
            cards.append(
                f'<div style="background:{surf};border:1px solid {bd};border-radius:16px;padding:20px;display:flex;align-items:center;gap:16px;">'
                f'{avatar}<div><div style="font-size:22px;font-weight:800;color:{ink};margin-bottom:4px;">{name}</div>'
                f'<div style="font-size:17px;color:{accent};font-weight:700;">{esc(g.get("role",""))}</div>'
                f'<div style="font-size:16px;color:{muted};margin-top:2px;">{esc(g.get("org",""))}</div></div></div>'
            )
        hd_text = blk.get("title") or blk.get("heading") or ""
        hd = f'<h2 style="font-size:22px;font-weight:900;color:{ink};margin-bottom:12px;">{esc(hd_text)}</h2>' if hd_text else ""
        return f'<section style="position:relative;z-index:5;">{hd}<div style="display:grid;grid-template-columns:repeat({cols},1fr);gap:16px;">{"".join(cards)}</div></section>'

    if btype == "timeline":
        items = blk.get("items") or []
        rows = "".join(
            f'<div style="display:grid;grid-template-columns:150px 20px 1fr;gap:12px;align-items:start;">'
            f'<div style="font-family:var(--font-numeric);font-size:21px;font-weight:700;color:{accent};">{esc(it.get("time",""))}</div>'
            f'<div style="display:flex;flex-direction:column;align-items:center;padding-top:7px;"><span style="width:10px;height:10px;border-radius:50%;background:{accent};"></span><span style="width:2px;height:36px;background:{bd};margin-top:5px;"></span></div>'
            f'<div><div style="font-size:21px;font-weight:800;color:{ink};margin-bottom:3px;">{esc(it.get("title",""))}</div><div style="font-size:17px;color:{muted};">{esc(it.get("meta", it.get("desc","")))}</div></div></div>'
            for it in items
        )
        hd_text = blk.get("title") or blk.get("heading") or ""
        hd = f'<div style="font-size:22px;font-weight:900;color:{ink};margin-bottom:14px;">{esc(hd_text)}</div>' if hd_text else ""
        return f'<section style="position:relative;z-index:5;background:{surf};border:1px solid {bd};border-radius:18px;padding:24px 28px;">{hd}<div style="display:flex;flex-direction:column;gap:12px;">{rows}</div></section>'

    if btype == "comparison":
        l_items = "".join(f'<li style="font-size:18.5px;line-height:1.55;color:{muted};">• {esc(x)}</li>' for x in (blk.get("left_items") or []))
        r_items = "".join(f'<li style="font-size:18.5px;line-height:1.55;color:{ink};font-weight:600;">✓ {esc(x)}</li>' for x in (blk.get("right_items") or []))
        return f"""<section style="position:relative;z-index:5;display:grid;grid-template-columns:1fr 1fr;gap:18px;">
          <div style="background:{surf};border:1px solid {bd};border-radius:16px;padding:22px 26px;">
            <div style="font-size:21px;font-weight:800;color:{muted};margin-bottom:12px;padding-bottom:10px;border-bottom:1px solid {bd};">{esc(blk.get("left_title","对比方案 A"))}</div>
            <ul style="list-style:none;display:flex;flex-direction:column;gap:8px;">{l_items}</ul>
          </div>
          <div style="background:{surf};border:2px solid {accent};border-radius:16px;padding:22px 26px;">
            <div style="font-size:21px;font-weight:900;color:{accent};margin-bottom:12px;padding-bottom:10px;border-bottom:1px solid {bd};">{esc(blk.get("right_title","推荐方案 B"))}</div>
            <ul style="list-style:none;display:flex;flex-direction:column;gap:8px;">{r_items}</ul>
          </div>
        </section>"""

    if btype == "process_steps":
        steps = blk.get("steps") or []
        cols = len(steps) or 1
        cells = "".join(
            f'<div style="background:{surf};border:1px solid {bd};border-radius:14px;padding:18px 20px;position:relative;">'
            f'<div style="font-family:var(--font-numeric);font-size:28px;font-weight:900;color:{accent};margin-bottom:6px;">0{i+1}</div>'
            f'<div style="font-size:20px;font-weight:800;color:{ink};margin-bottom:4px;">{esc(s.get("title",""))}</div>'
            f'<div style="font-size:16.5px;color:{muted};line-height:1.48;">{esc(s.get("desc",""))}</div></div>'
            for i, s in enumerate(steps)
        )
        hd_text = blk.get("title") or blk.get("heading") or ""
        hd = f'<h2 style="font-size:22px;font-weight:900;color:{ink};margin-bottom:12px;">{esc(hd_text)}</h2>' if hd_text else ""
        return f'<section style="position:relative;z-index:5;">{hd}<div style="display:grid;grid-template-columns:repeat({cols},1fr);gap:14px;">{cells}</div></section>'

    if btype == "quote_callout":
        return f"""<section style="position:relative;z-index:5;background:{surf};border-left:8px solid {accent};border-radius:0 14px 14px 0;padding:22px 28px;">
          <p style="font-size:22px;font-weight:700;line-height:1.58;color:{ink};">“{esc(blk.get("quote",""))}”</p>
          {f'<div style="margin-top:10px;font-size:17px;color:{accent};font-weight:700;text-align:right;">—— {esc(blk.get("author",""))}</div>' if blk.get("author") else ''}
        </section>"""

    if btype == "svg_bar_chart":
        bars = blk.get("bars") or []
        unit = esc(blk.get("unit", ""))
        row_h = 54
        svg_h = max(60, len(bars) * row_h + 12)
        svg_rows = []
        for idx, b in enumerate(bars):
            val = float(b.get("value", 0))
            max_v = float(b.get("max_value", 100)) or 100.0
            bar_w = max(24, int(520 * min(1.0, val / max_v)))
            y = idx * row_h + 10
            fill = accent if b.get("highlight") else accent2
            svg_rows.append(
                f'<text x="0" y="{y + 24}" fill="{ink}" font-size="19" font-weight="700">{esc(b.get("label",""))}</text>'
                f'<rect x="210" y="{y + 6}" width="520" height="24" rx="6" fill="{bd}" opacity="0.35"/>'
                f'<rect x="210" y="{y + 6}" width="{bar_w}" height="24" rx="6" fill="{fill}"/>'
                f'<text x="{224 + bar_w}" y="{y + 25}" fill="{accent if b.get("highlight") else ink}" font-size="20" font-weight="800">{esc(b.get("display")) if b.get("display") else f"{val:g}{unit}"}</text>'
            )
        hd_text = blk.get("title") or blk.get("heading") or ""
        hd = f'<div style="font-size:22px;font-weight:900;color:{ink};margin-bottom:12px;">{esc(hd_text)}</div>' if hd_text else ""
        return f'<section style="position:relative;z-index:5;background:{surf};border:1px solid {bd};border-radius:18px;padding:24px 28px;">{hd}<svg width="100%" viewBox="0 0 860 {svg_h}" xmlns="http://www.w3.org/2000/svg">{"".join(svg_rows)}</svg></section>'

    if btype == "framed_cutout":
        hpath = str(blk.get("hero_path") or "").strip()
        if not hpath:
            return ""
        if not Path(hpath).exists():
            return f'<div data-missing-asset="{esc(hpath)}" data-slot="framed_cutout" style="display:none;"></div>'
        h_px = int(blk.get("height", 380))
        badge_l = esc(blk.get("left_badge", ""))
        badge_r = esc(blk.get("right_badge", ""))
        overlay = ""
        if badge_l or badge_r:
            overlay = (
                f'<div style="position:absolute;bottom:18px;left:22px;right:22px;z-index:3;display:flex;justify-content:space-between;align-items:center;">'
                f'{f"""<span style="background:rgba(9,14,28,0.84);border:1px solid {accent};color:#FFFFFF;padding:8px 18px;border-radius:10px;font-size:18px;font-weight:800;">{badge_l}</span>""" if badge_l else "<span></span>"}'
                f'{f"""<span style="background:rgba(9,14,28,0.84);border:1px solid rgba(255,255,255,0.35);color:#FFFFFF;padding:8px 18px;border-radius:10px;font-size:18px;font-weight:700;">{badge_r}</span>""" if badge_r else ""}'
                f'</div>'
            )
        return (
            f'<section style="position:relative;z-index:5;flex:1;min-height:{h_px}px;border-radius:20px;overflow:hidden;border:1.5px solid {bd};">'
            f'<img src="{Path(hpath).resolve().as_uri()}" alt="Hero Frame" style="position:absolute;inset:0;width:100%;height:100%;object-fit:cover;display:block;">'
            f'<div style="position:absolute;inset:0;background:linear-gradient(to top,rgba(0,0,0,0.68) 0%,transparent 55%);"></div>'
            f'{overlay}</section>'
        )

    if btype == "media_gallery":
        items = blk.get("items") or []
        missing_markers = "".join(
            f'<div data-missing-asset="{esc(str(it.get("image_path")))}" data-slot="media_gallery" style="display:none;"></div>'
            for it in items
            if it.get("image_path") and not Path(it["image_path"]).exists()
        )
        valid = [it for it in items if it.get("image_path") and Path(it["image_path"]).exists()]
        if not valid:
            return missing_markers
        hd_text = blk.get("title") or blk.get("heading") or ""
        hd = f'<div style="font-size:22px;font-weight:900;color:{ink};margin-bottom:14px;">{esc(hd_text)}</div>' if hd_text else ""
        fit_default = "cover" if str(blk.get("fit", "contain")).lower() == "cover" else "contain"
        if len(valid) == 1:
            it = valid[0]
            uri = Path(it["image_path"]).resolve().as_uri()
            fit = "cover" if str(it.get("fit", fit_default)).lower() == "cover" else "contain"
            img_pad = "0" if fit == "cover" else "14px"
            img_bg = "#FFFFFF" if fit == "contain" else surf
            inner = (
                f'<div style="display:grid;grid-template-columns:280px 1fr;gap:24px;align-items:center;background:{surf};border:1px solid {bd};border-radius:18px;padding:20px 24px;">'
                f'<div style="width:280px;height:210px;background:{img_bg};border:1px solid {bd};border-radius:12px;overflow:hidden;display:flex;align-items:center;justify-content:center;padding:{img_pad};">'
                f'<img src="{uri}" alt="{esc(it.get("caption","展示图"))}" style="width:100%;height:100%;object-fit:{fit};display:block;"></div>'
                f'<div>'
                f'{f"""<div style="font-size:24px;font-weight:900;color:{ink};margin-bottom:8px;">{esc(it.get("caption",""))}</div>""" if it.get("caption") else ""}'
                f'{f"""<p style="font-size:18px;line-height:1.58;color:{muted};">{esc(it.get("desc",""))}</p>""" if it.get("desc") else ""}'
                f'</div></div>'
            )
            return f'<section style="position:relative;z-index:5;">{hd}{inner}{missing_markers}</section>'
        cols = 2 if len(valid) in (2, 4) else 3
        box_h = 220 if cols == 2 else 186
        cards = []
        if len(valid)>6:
            raise ValueError("GALLERY_CAPACITY: split the images into multiple groups")
        for it in valid:
            uri = Path(it["image_path"]).resolve().as_uri()
            fit = "cover" if str(it.get("fit", fit_default)).lower() == "cover" else "contain"
            img_pad = "0" if fit == "cover" else "12px"
            img_bg = "#FFFFFF" if fit == "contain" else surf
            cap = esc(it.get("caption", ""))
            desc = esc(it.get("desc", ""))
            cards.append(
                f'<div style="background:{surf};border:1px solid {bd};border-radius:16px;padding:12px;display:flex;flex-direction:column;gap:10px;">'
                f'<div style="width:100%;height:{box_h}px;background:{img_bg};border-radius:10px;overflow:hidden;border:1px solid {bd};display:flex;align-items:center;justify-content:center;padding:{img_pad};">'
                f'<img src="{uri}" alt="{cap or "展示图"}" style="width:100%;height:100%;object-fit:{fit};display:block;"></div>'
                f'{f"""<div style="padding:0 4px 2px;"><div style="font-size:18.5px;font-weight:800;color:{ink};text-align:center;">{cap}</div>{f"""<div style="font-size:15px;color:{muted};text-align:center;margin-top:2px;">{desc}</div>""" if desc else ""}</div>""" if (cap or desc) else ""}'
                f'</div>'
            )
        return f'<section style="position:relative;z-index:5;">{hd}<div style="display:grid;grid-template-columns:repeat({cols},1fr);gap:16px;">{"".join(cards)}</div>{missing_markers}</section>'

    if btype == "footer":
        ft_t = esc(blk.get("title", ""))
        ft_lines = "".join(f'<p style="font-size:18.5px;line-height:1.55;opacity:0.86;">{esc(ln)}</p>' for ln in (blk.get("lines") or []))
        qr = blk.get("qrcode") or {}
        ft_style = str(blk.get("footer_style") or t.get("_default_footer_style") or ("solid_dark" if not t["dark"] else "tinted_card")).lower()
        right = ""
        qr_img_path = (qr.get("image_path") or (qr.get("value") if qr.get("source_type") == "image" else "") or "").strip()
        qr_val = (qr.get("value") or qr.get("url") or "").strip()
        if qr.get("enabled") and qr_img_path and Path(qr_img_path).exists():
            qr_uri = Path(qr_img_path).resolve().as_uri()
            qr_bd = f"border:1px solid {bd};" if ft_style in ("minimal_line", "tinted_card") and not t["dark"] else ""
            right = f'<div style="display:flex;flex-direction:column;align-items:center;gap:6px;"><div style="width:116px;height:116px;background:#FFFFFF;padding:6px;border-radius:10px;{qr_bd}display:flex;align-items:center;justify-content:center;"><img src="{qr_uri}" alt="QR Code" style="width:100%;height:100%;object-fit:contain;display:block;"></div><span style="font-size:14px;font-weight:700;">{esc(qr.get("caption","扫码查看"))}</span></div>'
        elif qr.get("enabled") and qr_val:
            svg = generate_qr_svg(qr_val, fg="#0B1320", bg="#FFFFFF", border=2)
            qr_bd = f"border:1px solid {bd};" if ft_style in ("minimal_line", "tinted_card") and not t["dark"] else ""
            right = f'<div style="display:flex;flex-direction:column;align-items:center;gap:6px;"><div style="width:112px;height:112px;background:#FFFFFF;padding:7px;border-radius:10px;{qr_bd}">{svg}</div><span style="font-size:14px;font-weight:700;">{esc(qr.get("caption","扫码查看"))}</span></div>'
        elif blk.get("badge_text"):
            badge_col = "#FFFFFF" if ft_style == "accent_band" else accent
            right = f'<div style="border-left:2px solid {bd};padding-left:24px;font-size:21px;font-weight:900;color:{badge_col};white-space:nowrap;">{esc(blk.get("badge_text",""))}</div>'
        cols = "1fr auto" if right else "1fr"
        if ft_style == "minimal_line":
            return f'<footer style="position:relative;z-index:5;margin-top:auto;color:{ink};border-top:2px solid {accent};padding:22px 4px 4px;display:grid;grid-template-columns:{cols};gap:24px;align-items:center;"><div>{f"""<h3 style="font-size:23px;font-weight:900;margin-bottom:6px;color:{ink};">{ft_t}</h3>""" if ft_t else ""}{ft_lines}</div>{right}</footer>'
        if ft_style == "tinted_card":
            return f'<footer style="position:relative;z-index:5;margin-top:auto;background:{surf};color:{ink};border:1.5px solid {bd};border-left:6px solid {accent};border-radius:16px;padding:22px 30px;display:grid;grid-template-columns:{cols};gap:24px;align-items:center;"><div>{f"""<h3 style="font-size:23px;font-weight:900;margin-bottom:6px;color:{ink};">{ft_t}</h3>""" if ft_t else ""}{ft_lines}</div>{right}</footer>'
        if ft_style == "accent_band":
            b_ink = _btn_ink(accent)
            return f'<footer style="position:relative;z-index:5;margin-top:auto;background:{accent};color:{b_ink};border-radius:16px;padding:22px 30px;display:grid;grid-template-columns:{cols};gap:24px;align-items:center;"><div>{f"""<h3 style="font-size:23px;font-weight:900;margin-bottom:6px;">{ft_t}</h3>""" if ft_t else ""}{ft_lines}</div>{right}</footer>'
        ft_bg = "#111315" if not t["dark"] else surf
        ft_ink = "#FFFFFF" if not t["dark"] else ink
        return f'<footer style="position:relative;z-index:5;margin-top:auto;background:{ft_bg};color:{ft_ink};border:1px solid {bd};border-left:8px solid {accent};border-radius:14px;padding:22px 30px;display:grid;grid-template-columns:{cols};gap:24px;align-items:center;"><div>{f"""<h3 style="font-size:23px;font-weight:900;margin-bottom:6px;">{ft_t}</h3>""" if ft_t else ""}{ft_lines}</div>{right}</footer>'

    return ""


def compose_blocks_to_html(spec: dict) -> str:
    aspect = spec.get("aspect_ratio", "9:16")
    w, h, is_landscape = ASPECT_DIMS.get(aspect, (1080, 1920, False))
    auto_long = bool(spec.get("auto_long", False))
    compact = aspect in ("1:1", "2.35:1")

    t = dict(THEMES.get(spec.get("theme", "byd_tech_dark"), THEMES["byd_tech_dark"]))

    # Optional Phase-1.5+ Auto Color Extraction from Hero Image (WCAG AA guaranteed)
    if spec.get("auto_palette"):
        cand_hero = (spec.get("ai_hero") or {}).get("hero_path")
        if not cand_hero:
            for b in (spec.get("blocks") or []):
                if b.get("type") == "framed_cutout" and b.get("hero_path"):
                    cand_hero = b.get("hero_path")
                    break
        if cand_hero and Path(cand_hero).exists():
            force_m = "dark" if spec.get("auto_palette") == "dark" else ("light" if spec.get("auto_palette") == "light" else None)
            extracted = extract_palette_from_image(cand_hero, force_mode=force_m)
            t.update(extracted)

    # Optional Opt-In Enterprise Brand VI Palette (disabled by default; defaults to bright light VI unless brand_palette_dark=True)
    if spec.get("use_brand_palette") and spec.get("brand_id"):
        bp_dark = bool(spec.get("brand_palette_dark", False))
        bp = get_brand_palette(spec.get("brand_id"), dark=bp_dark)
        if bp:
            t.update(bp)

    if spec.get("use_brand_logo"):
        t["_use_brand_logo"] = True
    if spec.get("brand_id"):
        t["_brand_id"] = spec.get("brand_id")

    for k, v in (spec.get("theme_tokens") or {}).items():
        if v is not None and v != "":
            t[k] = v

    blocks = spec.get("blocks") or []
    body_blocks = [b for b in blocks if b.get("type") not in ("masthead", "footer")]
    has_visual_media = bool((spec.get("ai_hero") or {}).get("enabled")) or any(b.get("type") == "framed_cutout" for b in blocks)
    is_sparse_portrait = (aspect == "9:16" and not auto_long and len(body_blocks) <= 3)

    # Smart anti-template defaults: avoid monotonous black brick footer & grid on visual photography posters
    if spec.get("footer_style"):
        t["_default_footer_style"] = spec["footer_style"]
    elif not t["dark"] and has_visual_media:
        t["_default_footer_style"] = "tinted_card"

    bg_pattern = spec.get("bg_pattern")
    if bg_pattern is None:
        bg_pattern = "none" if has_visual_media else "grid"
    bg_layer_html = ""
    if bg_pattern == "grid":
        bg_layer_html = '<div class="bg-grid"></div>'
    elif bg_pattern == "dots":
        bg_layer_html = '<div class="bg-dots"></div>'

    # Smartly expand framed_cutout height on sparse 9:16 posters so breathing room goes to visuals, not dead gaps
    adj_blocks = []
    for b in blocks:
        if is_sparse_portrait and b.get("type") == "framed_cutout" and int(b.get("height", 380)) <= 440:
            b = dict(b)
            b["height"] = 560
        adj_blocks.append(b)

    rendered = [render_block(b, t, is_landscape=is_landscape, compact=compact) for b in adj_blocks]
    rendered = [r for r in rendered if r]

    pad = "38px 56px" if aspect == "2.35:1" else ("48px 64px" if is_landscape else "48px 58px")
    height_css = f"min-height:{h}px;height:auto;" if auto_long else f"height:{h}px;"
    canvas_cls = "auto-long" if auto_long else "fixed-canvas"
    wm = esc(spec.get("watermark", ""))
    wm_html = f'<div class="bleed-watermark" style="font-size:{200 if compact else 280}px;top:70px;right:-30px;">{wm}</div>' if wm else ""

    # Phase 2 Defensive AI Hero Stage (top_feather for portrait, side_feather for landscape, auto-fallback if missing)
    ai_stage_html = ""
    ai_spacer_html = ""
    hero_cfg = spec.get("ai_hero") or {}
    hpath = hero_cfg.get("hero_path") or ""
    if hero_cfg.get("enabled") and hpath and Path(hpath).exists():
        h_uri = Path(hpath).resolve().as_uri()
        slot_style = hero_cfg.get("slot_style", "side_feather" if is_landscape else "top_feather")
        if slot_style == "side_feather" and is_landscape:
            ai_stage_html = f"""
    <div style="position:absolute;top:0;right:0;width:{int(w*0.54)}px;height:{h}px;z-index:1;overflow:hidden;">
      <img src="{h_uri}" alt="AI Hero" style="width:100%;height:100%;object-fit:cover;">
      <div style="position:absolute;inset:0;background:linear-gradient(to right,{t['bg']} 0%,rgba(0,0,0,0.08) 38%,transparent 100%);"></div>
    </div>"""
        elif slot_style == "full_bleed_top":
            stage_h = int(hero_cfg.get("stage_height", 620 if is_sparse_portrait else 500))
            if not auto_long and not is_landscape:
                # Flow-based flex:1 hero stage absorbs remaining vertical space -> zero bottom dead whitespace
                min_h = min(stage_h, 460)
                ai_stage_html = f"""
    <div style="margin:-48px -58px 0 -58px;flex:1;min-height:{min_h}px;position:relative;z-index:1;overflow:hidden;border-radius:0 0 28px 28px;">
      <img src="{h_uri}" alt="AI Hero" style="position:absolute;inset:0;width:100%;height:100%;object-fit:cover;object-position:center 45%;">
      <div style="position:absolute;inset:0;background:linear-gradient(to bottom,rgba(0,0,0,0.16) 0%,transparent 35%,rgba(0,0,0,0.12) 100%);"></div>
    </div>"""
                ai_spacer_html = ""
            else:
                spacer_h = int(hero_cfg.get("spacer_height", stage_h - 32))
                ai_stage_html = f"""
    <div style="position:absolute;top:0;left:0;width:{w}px;height:{stage_h}px;z-index:1;overflow:hidden;border-radius:0 0 28px 28px;">
      <img src="{h_uri}" alt="AI Hero" style="width:100%;height:100%;object-fit:cover;object-position:center 45%;">
      <div style="position:absolute;inset:0;background:linear-gradient(to bottom,rgba(0,0,0,0.16) 0%,transparent 35%,rgba(0,0,0,0.12) 100%);"></div>
    </div>"""
                ai_spacer_html = f'<div style="height:{spacer_h}px;flex-shrink:0;"></div>'
        elif slot_style == "top_feather":
            stage_h = int(hero_cfg.get("stage_height", 580))
            spacer_h = int(hero_cfg.get("spacer_height", 300))
            if is_sparse_portrait and stage_h <= 600:
                stage_h = 740
                spacer_h = max(spacer_h, 450)
            ai_stage_html = f"""
    <div style="position:absolute;top:0;left:0;width:{w}px;height:{stage_h}px;z-index:1;overflow:hidden;">
      <img src="{h_uri}" alt="AI Hero" style="width:100%;height:100%;object-fit:cover;object-position:center 45%;">
      <div style="position:absolute;inset:0;background:linear-gradient(to bottom,rgba(0,0,0,0.28) 0%,transparent 28%,{t['bg']} 94%);"></div>
    </div>"""
            ai_spacer_html = f'<div style="height:{spacer_h}px;flex-shrink:0;"></div>'

    canvas_gap = "18px" if compact else ("26px" if is_landscape else "32px")

    return f"""<!DOCTYPE html>
<html lang="zh-CN">
<head>
  <meta charset="UTF-8">
  <title>{esc(spec.get("title", "Composed Poster"))}</title>
  <style>
{get_local_font_css()}
*, *::before, *::after {{ box-sizing: border-box; margin: 0; padding: 0; }}
html, body {{ width: {w}px; margin: 0; padding: 0; overflow-x: hidden; -webkit-font-smoothing: antialiased; font-family: var(--font-sans); font-kerning: normal; font-feature-settings: "palt" 1, "kern" 1; }}
.poster-canvas {{
  position: relative; width: {w}px; {height_css} overflow: hidden;
  display: flex; flex-direction: column; justify-content: flex-start; gap: {canvas_gap};
  background: {t['bg']}; color: {t['ink']}; padding: {pad};
}}
.bg-grid {{
  position: absolute; inset: 0; pointer-events: none; background-size: 80px 80px;
  background-image: linear-gradient(to right, {t['grid']} 1px, transparent 1px), linear-gradient(to bottom, {t['grid']} 1px, transparent 1px);
}}
.bg-dots {{
  position: absolute; inset: 0; pointer-events: none; background-size: 28px 28px;
  background-image: radial-gradient({t['grid']} 1.5px, transparent 1.5px);
}}
.grain-overlay {{
  position: absolute; inset: 0; pointer-events: none; z-index: 50; opacity: 0.038; mix-blend-mode: overlay;
  background-image: url("data:image/svg+xml,%3Csvg viewBox='0 0 256 256' xmlns='http://www.w3.org/2000/svg'%3E%3Cfilter id='n'%3E%3CfeTurbulence type='fractalNoise' baseFrequency='0.82' numOctaves='3' stitchTiles='stitch'/%3E%3C/filter%3E%3Crect width='100%25' height='100%25' filter='url(%23n)'/%3E%3C/svg%3E");
}}
.bleed-watermark {{
  position: absolute; font-family: var(--font-numeric); font-weight: 900; line-height: 0.84;
  color: transparent; -webkit-text-stroke: 2px {t['wm']}; pointer-events: none; user-select: none; white-space: nowrap; z-index: 1;
}}
  </style>
</head>
<body>
  <div class="poster-canvas {canvas_cls}">
    {bg_layer_html}
    <div class="grain-overlay"></div>
    {wm_html}
    {ai_stage_html}
    {ai_spacer_html}
    {"".join(rendered)}
  </div>
</body>
</html>
"""


def main():
    parser = argparse.ArgumentParser(description="Compose 10-Block Multi-Aspect Lego Poster HTML")
    parser.add_argument("spec_json", type=Path)
    parser.add_argument("output_html", type=Path)
    args = parser.parse_args()
    spec = json.loads(args.spec_json.read_text(encoding="utf-8"))
    html_out = compose_blocks_to_html(spec)
    args.output_html.parent.mkdir(parents=True, exist_ok=True)
    args.output_html.write_text(html_out, encoding="utf-8")
    print(f"Composed multi-aspect Lego HTML ({spec.get('aspect_ratio','9:16')}) -> {args.output_html}")


if __name__ == "__main__":
    main()
