#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Gallery-Grade Poster Layout Archetype Engine (100% Offline, Multi-BU Neutral).
Breaks out of the single "top-image + cards + black footer" template mold by
providing 6 distinct graphic-design composition archetypes:

  1. full_bleed_overlay  : 100% edge-to-edge full-bleed hero with giant typography
                           placed directly in the auto-detected quiet zone + frosted glass strip
  2. editorial_magazine  : Monocle / Wallpaper* style — giant top masthead & headline
                           ABOVE a crisp horizontal photo plate + 2-column Swiss editorial notes
  3. vertical_oriental   : New-Chinese poetic layout — right-aligned vertical serif headline
                           (writing-mode: vertical-rl) + vermilion seal stamp + airy colophon
  4. mega_number         : Colossal 260-320px Barlow Condensed typographic sculpture
                           (e.g. "2026", "48H", "V4.0", "100%") anchoring asymmetric layout
  5. diagonal_kinetic    : Dynamic clip-path diagonal hero slash + tilted kinetic banner
                           for sports, hackathons, campus recruiting & energetic events
  6. ceremonial_center   : Fine-art double hairline border + symmetrical centered serif
                           typography + crest emblem for VIP dinners, invitations & galas
"""
import argparse
import html as html_lib
import json
import re
import sys
from pathlib import Path
from typing import Any

sys.path.insert(0, str(Path(__file__).resolve().parent))
from font_loader import get_local_font_css
from make_qrcode import generate_qr_svg
from color_extractor import extract_palette_from_image, detect_safe_text_zone
from brand_vi import get_brand_palette, render_brand_mark_html

ARCHETYPES = [
    "full_bleed_overlay",
    "editorial_magazine",
    "vertical_oriental",
    "mega_number",
    "diagonal_kinetic",
    "ceremonial_center",
]

BASE_RESET = """
*, *::before, *::after { box-sizing: border-box; margin: 0; padding: 0; }
html, body {
  width: 1080px; margin: 0; padding: 0; overflow-x: hidden;
  -webkit-font-smoothing: antialiased; text-rendering: geometricPrecision;
  font-family: var(--font-sans); font-kerning: normal;
  font-feature-settings: "palt" 1, "kern" 1;
}
.poster-canvas {
  position: relative; width: 1080px; height: 1920px; overflow: hidden;
}
.grain-overlay {
  position: absolute; inset: 0; pointer-events: none; z-index: 40; opacity: 0.032; mix-blend-mode: overlay;
  background-image: url("data:image/svg+xml,%3Csvg viewBox='0 0 256 256' xmlns='http://www.w3.org/2000/svg'%3E%3Cfilter id='n'%3E%3CfeTurbulence type='fractalNoise' baseFrequency='0.82' numOctaves='3' stitchTiles='stitch'/%3E%3C/filter%3E%3Crect width='100%25' height='100%25' filter='url(%23n)'/%3E%3C/svg%3E");
}
"""


def esc(v: Any) -> str:
    return html_lib.escape(str(v or ""), quote=True)


def has_mega_stat(brief: dict) -> bool:
    return any(c.isdecimal() for c in str(brief.get("mega_stat", "")))


def agenda_items(brief: dict) -> list[dict[str, str]]:
    """Freeze supported source fields before rendering. A row may have no time."""
    items = brief.get("items") or brief.get("list_items") or []
    if not isinstance(items, list) or len(items) > 4:
        raise ValueError("AGENDA_CAPACITY: archetypes support up to four items. Use compose or canvas.")
    rows = []
    for i, item in enumerate(items):
        if not isinstance(item, dict):
            raise ValueError(f"INVALID_AGENDA_ITEM: items[{i}]")
        fields = ("date", "time", "tag", "title", "location", "desc", "meta")
        row = {k: str(item[k]).strip() for k in fields if item.get(k) is not None and str(item[k]).strip()}
        if not row.get("title"):
            raise ValueError(f"MISSING_AGENDA_TITLE: items[{i}].title")
        rows.append(row)
    return rows


def _fields(item: dict, *keys: str) -> str:
    spans = []
    for key in keys:
        if key in item:
            repeated = ' data-allow-dup="true"' if key in ("date", "time") else ""
            spans.append(f'<span data-agenda-field="{key}"{repeated}>{esc(item[key])}</span>')
    return " · ".join(spans)


def _when(item: dict) -> str:
    return _fields(item, "date", "time", "tag")


def _details(item: dict) -> str:
    return _fields(item, "location", "desc", "meta")


def _cjk_units(text: str) -> float:
    return sum(1.0 if ord(c) > 127 else 0.55 for c in str(text or ""))


def _poster_h1(text: str, max_px: int = 132, min_px: int = 76) -> int:
    u = _cjk_units(text)
    if u <= 6.5:
        return max_px
    if u <= 9.5:
        return max(min_px, int(max_px * 0.84))
    if u <= 13.5:
        return max(min_px, int(max_px * 0.72))
    return min_px


def _resolve_palette(brief: dict, force_mode: str | None = None) -> dict:
    pal = {
        "dark": False,
        "bg": "#F5F3EE",
        "surface": "#FFFFFF",
        "ink": "#141619",
        "muted": "#525866",
        "accent": "#C81E2B",
        "accent2": "#1F2937",
        "border": "#DDD8CE",
    }
    hero_path = brief.get("hero_path") or ""
    if brief.get("auto_palette", True) and hero_path and Path(hero_path).exists():
        ext = extract_palette_from_image(hero_path, force_mode=force_mode)
        pal.update(ext)
    if brief.get("use_brand_palette"):
        b_hint = brief.get("brand_id") or brief.get("brand_mark")
        b_dark = (force_mode == "dark") if force_mode else bool(brief.get("brand_palette_dark", pal.get("dark", False)))
        bp = get_brand_palette(b_hint, dark=b_dark)
        if bp:
            pal.update(bp)
    for k, v in (brief.get("theme_tokens") or {}).items():
        if v is not None and v != "":
            pal[k] = v
    return pal


def _hero_uri(brief: dict) -> str:
    hp = brief.get("hero_path") or ""
    if hp and Path(hp).exists():
        return Path(hp).resolve().as_uri()
    return ""


def _qr_html(brief: dict, size: int = 108, caption_color: str = "#111315", border_css: str = "") -> str:
    qr = brief.get("qrcode") or {}
    if not qr.get("enabled"):
        return ""
    img_path = (qr.get("image_path") or (qr.get("value") if qr.get("source_type") == "image" else "") or "").strip()
    val = (qr.get("value") or qr.get("url") or "").strip()
    cap = esc(qr.get("caption", "扫码查看"))
    if img_path and Path(img_path).exists():
        qr_uri = Path(img_path).resolve().as_uri()
        inner = f'<img src="{qr_uri}" alt="QR Code" style="width:100%;height:100%;object-fit:contain;display:block;">'
    elif val:
        inner = generate_qr_svg(val, fg="#0B1320", bg="#FFFFFF", border=2)
    else:
        return ""
    return (
        f'<div style="display:flex;flex-direction:column;align-items:center;gap:6px;flex-shrink:0;">'
        f'<div style="width:{size}px;height:{size}px;background:#FFFFFF;padding:6px;border-radius:10px;{border_css}display:flex;align-items:center;justify-content:center;">{inner}</div>'
        f'<span style="font-size:13.5px;font-weight:700;color:{caption_color};letter-spacing:0.06em;">{cap}</span>'
        f'</div>'
    )


def _masthead_inline(brief: dict, ink: str, accent: str, border: str, dark_bg: bool | None = None) -> str:
    bm_raw = str(brief.get("brand_mark", "") or "")
    org = esc(brief.get("org_name", ""))
    badge = esc(brief.get("badge", ""))
    if dark_bg is None:
        dark_bg = ink.upper() in ("#FFFFFF", "#F8FAFC", "#F5EFE6", "#F6F0E4", "#F4F5F3", "#F0F7FF")
    left = []
    bm_html = render_brand_mark_html(
        bm_raw,
        accent=accent,
        dark_bg=dark_bg,
        use_brand_logo=bool(brief.get("use_brand_logo", False)),
        brand_id=brief.get("brand_id"),
        text_font_css="var(--font-numeric)",
        text_size_px=32,
    )
    if bm_html:
        left.append(f'<span data-slot="brand_mark" style="display:inline-flex;align-items:center;">{bm_html}</span>')
    if bm_html and org:
        left.append(f'<span style="width:1.5px;height:20px;background:{border};"></span>')
    if org:
        left.append(f'<span data-slot="org_name" style="font-size:19px;font-weight:700;color:{ink};letter-spacing:0.04em;">{org}</span>')
    right = (
        f'<span style="border:1.5px solid {accent};color:{accent};font-family:var(--font-mono);font-size:14px;font-weight:800;padding:6px 14px;border-radius:999px;letter-spacing:0.12em;">{badge}</span>'
        if badge else ""
    )
    if not left and not right:
        return ""
    return f'<header style="display:flex;justify-content:space-between;align-items:center;position:relative;z-index:10;"><div style="display:flex;align-items:center;gap:14px;">{"".join(left)}</div>{right}</header>'


# ==============================================================================
# 1. FULL BLEED OVERLAY (Edge-to-Edge Photography + Auto Quiet-Zone Typography)
# ==============================================================================
def _render_full_bleed_overlay(brief: dict) -> str:
    pal = _resolve_palette(brief)
    h_uri = _hero_uri(brief)
    hp = brief.get("hero_path") or ""
    zone = detect_safe_text_zone(hp) if (hp and Path(hp).exists()) else {"best_zone": "top", "zone_is_dark": False, "recommended_ink": "#111315", "recommended_muted": "rgba(17,19,21,0.75)", "scrim": "rgba(255,255,255,0.74)"}

    # Place giant title in the cleanest detected zone (top or bottom)
    title_at_top = zone["best_zone"] == "top"
    ink = zone["recommended_ink"]
    muted = zone["recommended_muted"]
    is_dark_zone = zone["zone_is_dark"]
    accent = "#FFFFFF" if is_dark_zone else pal["accent"]
    scrim_grad = (
        f"linear-gradient(to bottom, {zone['scrim']} 0%, rgba(0,0,0,0) 48%, rgba(8,12,20,0.72) 100%)"
        if title_at_top
        else f"linear-gradient(to bottom, rgba(8,12,20,0.45) 0%, rgba(0,0,0,0) 32%, {zone['scrim']} 68%, rgba(8,12,20,0.86) 100%)"
    )

    h1_sz = _poster_h1(brief.get("title", ""), max_px=134, min_px=84)
    h1_font = "var(--font-serif)" if brief.get("title_font") == "serif" else "var(--font-display)"
    items = brief["items"]
    chips = "".join(
        f'<div data-agenda-item style="flex:1;min-width:190px;padding:14px 18px;border-left:3px solid {pal["accent"]};background:rgba(255,255,255,0.12);">'
        f'<div style="font-size:24px;color:#FFFFFF;font-weight:700;">{_when(it)}</div>'
        f'<div style="font-size:19px;font-weight:800;color:#FFFFFF;margin-bottom:4px;">{_fields(it, "title")}</div>'
        f'<div style="font-size:15px;color:rgba(255,255,255,0.82);line-height:1.45;">{_details(it)}</div></div>'
        for it in items
    )
    qr = _qr_html(brief, size=104, caption_color="#FFFFFF")
    bg_img = f'<img src="{h_uri}" alt="Full Bleed Hero" style="position:absolute;inset:0;width:100%;height:100%;object-fit:cover;z-index:1;">' if h_uri else f'<div style="position:absolute;inset:0;background:linear-gradient(135deg,{pal["accent"]},{pal["accent2"]});z-index:1;"></div>'

    hero_block = f"""
    <section style="position:relative;z-index:10;padding:12px 0;">
      {f'<div data-slot="kicker" style="font-family:var(--font-mono);font-size:15px;font-weight:700;letter-spacing:0.28em;color:{accent};margin-bottom:16px;text-transform:uppercase;">{esc(brief.get("kicker",""))}</div>' if brief.get("kicker") else ''}
      <h1 style="font-family:{h1_font};font-size:{h1_sz}px;font-weight:900;line-height:1.05;letter-spacing:-0.02em;text-wrap:balance;color:{ink};margin-bottom:20px;text-shadow:{'0 4px 28px rgba(0,0,0,0.32)' if is_dark_zone else '0 2px 18px rgba(255,255,255,0.55)'};">{esc(brief.get("title",""))}</h1>
      {f'<p style="font-size:24px;line-height:1.52;color:{muted};max-width:860px;font-weight:500;">{esc(brief.get("subtitle",""))}</p>' if brief.get("subtitle") else ''}
    </section>
    """

    glass_card = f"""
    <section style="position:relative;z-index:10;background:rgba(12,16,24,0.68);backdrop-filter:blur(18px);-webkit-backdrop-filter:blur(18px);border:1px solid rgba(255,255,255,0.18);border-radius:22px;padding:28px 32px;display:flex;flex-direction:column;gap:20px;">
      {f'<div style="display:flex;gap:14px;flex-wrap:wrap;">{chips}</div>' if chips else ''}
      <div style="display:grid;grid-template-columns:{'1fr auto' if qr else '1fr'};gap:24px;align-items:center;border-top:{'1px solid rgba(255,255,255,0.16);padding-top:18px;' if chips else 'none;'}">
        <div>
          <div style="font-size:23px;font-weight:900;color:#FFFFFF;margin-bottom:6px;">{esc(brief.get("footer_title",""))}</div>
          {"".join(f'<p style="font-size:17px;color:rgba(255,255,255,0.82);line-height:1.5;">{esc(ln)}</p>' for ln in (brief.get("footer_lines") or []))}
        </div>
        {qr}
      </div>
    </section>
    """

    top_head = _masthead_inline(brief, "#FFFFFF" if (is_dark_zone or not title_at_top) else "#111315", accent, "rgba(255,255,255,0.35)" if is_dark_zone else "rgba(17,19,21,0.22)")
    body_flow = f"{top_head}{hero_block}<div style='flex:1;'></div>{glass_card}" if title_at_top else f"{top_head}<div style='flex:1;'></div>{hero_block}{glass_card}"

    return f"""<!DOCTYPE html><html lang="zh-CN"><head><meta charset="UTF-8"><title>{esc(brief.get("title",""))}</title>
<style>{get_local_font_css()}{BASE_RESET}</style></head>
<body><div class="poster-canvas" style="display:flex;flex-direction:column;gap:28px;padding:54px 60px;">
  {bg_img}
  <div style="position:absolute;inset:0;background:{scrim_grad};z-index:2;pointer-events:none;"></div>
  <div class="grain-overlay"></div>
  {body_flow}
</div></body></html>"""


# ==============================================================================
# 2. EDITORIAL MAGAZINE (Giant Headline ABOVE Photo Plate + 2-Col Notes)
# ==============================================================================
def _render_editorial_magazine(brief: dict) -> str:
    pal = _resolve_palette(brief, force_mode="light")
    h_uri = _hero_uri(brief)
    h1_sz = _poster_h1(brief.get("title", ""), max_px=126, min_px=80)
    h1_font = "var(--font-serif)" if brief.get("title_font") == "serif" else "var(--font-display)"
    items = brief["items"]
    cols_html = "".join(
        f'<div data-agenda-item style="border-top:2px solid {pal["ink"]};padding-top:14px;">'
        f'<div style="font-family:var(--font-numeric);font-size:15px;font-weight:800;color:{pal["accent"]};letter-spacing:0.14em;margin-bottom:6px;">{_when(it)}</div>'
        f'<div style="font-size:21px;font-weight:800;color:{pal["ink"]};margin-bottom:6px;line-height:1.3;">{_fields(it, "title")}</div>'
        f'<div style="font-size:16.5px;color:{pal["muted"]};line-height:1.52;">{_details(it)}</div></div>'
        for it in items
    )
    qr = _qr_html(brief, size=104, caption_color=pal["ink"], border_css=f"border:1px solid {pal['border']};")
    photo_plate = (
        f'<div style="width:100%;flex:1;min-height:520px;border-radius:8px;overflow:hidden;position:relative;z-index:10;">'
        f'<img src="{h_uri}" alt="Editorial Plate" style="position:absolute;inset:0;width:100%;height:100%;object-fit:cover;display:block;"></div>'
        if h_uri else ""
    )

    return f"""<!DOCTYPE html><html lang="zh-CN"><head><meta charset="UTF-8"><title>{esc(brief.get("title",""))}</title>
<style>{get_local_font_css()}{BASE_RESET}</style></head>
<body><div class="poster-canvas" style="background:{pal['bg']};color:{pal['ink']};padding:52px 60px;display:flex;flex-direction:column;gap:28px;">
  <div class="grain-overlay"></div>
  {_masthead_inline(brief, pal['ink'], pal['accent'], pal['border'])}
  <div style="border-top:3px solid {pal['ink']};border-bottom:1px solid {pal['border']};padding:22px 0 20px;position:relative;z-index:10;flex-shrink:0;">
    {f'<div data-slot="kicker" style="font-family:var(--font-mono);font-size:14px;font-weight:700;letter-spacing:0.28em;color:{pal["accent"]};margin-bottom:14px;">{esc(brief.get("kicker",""))}</div>' if brief.get("kicker") else ''}
    <h1 style="font-family:{h1_font};font-size:{h1_sz}px;font-weight:900;line-height:1.05;letter-spacing:-0.025em;text-wrap:balance;color:{pal['ink']};margin-bottom:14px;">{esc(brief.get("title",""))}</h1>
    {f'<p style="font-size:22px;line-height:1.55;color:{pal["muted"]};">{esc(brief.get("subtitle",""))}</p>' if brief.get("subtitle") else ''}
  </div>
  {photo_plate}
  {f'<section style="display:grid;grid-template-columns:1fr 1fr;gap:22px 32px;position:relative;z-index:10;flex-shrink:0;">{cols_html}</section>' if cols_html else ''}
  <footer style="flex-shrink:0;border-top:2px solid {pal['accent']};padding-top:20px;display:grid;grid-template-columns:{'1fr auto' if qr else '1fr'};gap:24px;align-items:center;position:relative;z-index:10;">
    <div>
      <div style="font-size:22px;font-weight:900;color:{pal['ink']};margin-bottom:5px;">{esc(brief.get("footer_title",""))}</div>
      {"".join(f'<p style="font-size:17px;color:{pal["muted"]};line-height:1.5;">{esc(ln)}</p>' for ln in (brief.get("footer_lines") or []))}
    </div>
    {qr}
  </footer>
</div></body></html>"""


# ==============================================================================
# 3. VERTICAL ORIENTAL (Right-Aligned Vertical Chinese Serif + Red Seal Stamp)
# ==============================================================================
def _render_vertical_oriental(brief: dict) -> str:
    pal = _resolve_palette(brief, force_mode="light")
    h_uri = _hero_uri(brief)
    raw_t = str(brief.get("title", ""))
    # Split title into 1-2 vertical columns cleanly
    parts = [p.strip() for p in re.split(r"[·，|]", raw_t, maxsplit=1) if p.strip()]
    if len(parts) == 1 and len(raw_t) > 8:
        mid = len(raw_t) // 2
        parts = [raw_t[:mid], raw_t[mid:]]
    v_size = 96 if max((len(p) for p in parts), default=6) <= 7 else 78
    v_cols = "".join(
        f'<div style="writing-mode:vertical-rl;text-orientation:upright;font-family:var(--font-serif);font-size:{v_size}px;font-weight:900;letter-spacing:0.16em;line-height:1.15;color:{pal["ink"]};">{esc(p)}</div>'
        for p in parts
    )
    seal_txt = esc((brief.get("brand_mark") or brief.get("badge") or "雅集")[:2])
    items = brief["items"]
    sched = "".join(
        f'<div data-agenda-item style="display:flex;gap:18px;align-items:baseline;padding:10px 0;border-bottom:1px solid {pal["border"]};">'
        f'<span style="font-family:var(--font-numeric);font-size:24px;font-weight:700;color:{pal["accent"]};min-width:84px;">{_when(it)}</span>'
        f'<span style="font-size:24px;font-weight:800;color:{pal["ink"]};">{_fields(it, "title")}</span>'
        f'<span style="font-size:19px;color:{pal["muted"]};margin-left:auto;">{_details(it)}</span></div>'
        for it in items
    )
    qr = _qr_html(brief, size=100, caption_color=pal["ink"], border_css=f"border:1px solid {pal['border']};")

    return f"""<!DOCTYPE html><html lang="zh-CN"><head><meta charset="UTF-8"><title>{esc(raw_t)}</title>
<style>{get_local_font_css()}{BASE_RESET}</style></head>
<body><div class="poster-canvas" style="background:{pal['bg']};color:{pal['ink']};padding:56px 64px;display:flex;flex-direction:column;gap:28px;">
  {f'<div style="position:absolute;top:0;left:0;width:1080px;height:1320px;z-index:1;overflow:hidden;"><img src="{h_uri}" style="width:100%;height:100%;object-fit:cover;opacity:0.94;"><div style="position:absolute;inset:0;background:linear-gradient(to bottom,rgba(255,255,255,0.10) 0%,rgba(255,255,255,0.22) 60%,{pal["bg"]} 94%);"></div></div>' if h_uri else ''}
  <div class="grain-overlay"></div>
  {_masthead_inline(brief, pal['ink'], pal['accent'], pal['border'])}
  <section style="position:relative;z-index:10;flex:1;display:flex;justify-content:space-between;padding:24px 12px 16px;">
    <div style="max-width:460px;align-self:flex-end;padding-bottom:12px;">
      {f'<div data-slot="kicker" style="font-family:var(--font-mono);font-size:14px;font-weight:700;letter-spacing:0.26em;color:{pal["accent"]};margin-bottom:14px;">{esc(brief.get("kicker",""))}</div>' if brief.get("kicker") else ''}
      <p style="font-family:var(--font-serif);font-size:23px;line-height:1.82;color:{pal['ink']};">{esc(brief.get("subtitle",""))}</p>
    </div>
    <div style="display:flex;flex-direction:row-reverse;align-items:flex-start;gap:26px;padding-top:24px;">
      {v_cols}
      <div style="width:48px;padding:10px 6px;border:2.5px solid #B91C1C;border-radius:4px;color:#B91C1C;font-family:var(--font-serif);font-size:22px;font-weight:900;writing-mode:vertical-rl;text-orientation:upright;letter-spacing:0.15em;text-align:center;margin-top:12px;">{seal_txt}</div>
    </div>
  </section>
  {f'<section style="position:relative;z-index:10;flex-shrink:0;background:rgba(255,255,255,0.84);border:1px solid {pal["border"]};border-radius:12px;padding:20px 28px;">{sched}</section>' if sched else ''}
  <footer style="position:relative;z-index:10;flex-shrink:0;border-top:1.5px solid {pal['border']};padding-top:20px;display:grid;grid-template-columns:{'1fr auto' if qr else '1fr'};gap:24px;align-items:center;">
    <div>
      <div style="font-family:var(--font-serif);font-size:22px;font-weight:800;color:{pal['ink']};margin-bottom:6px;">{esc(brief.get("footer_title",""))}</div>
      {"".join(f'<p style="font-size:17px;color:{pal["muted"]};line-height:1.55;">{esc(ln)}</p>' for ln in (brief.get("footer_lines") or []))}
    </div>
    {qr}
  </footer>
</div></body></html>"""


# ==============================================================================
# 4. MEGA NUMBER (Colossal 280px Typographic Sculpture Anchor)
# ==============================================================================
def _render_mega_number(brief: dict) -> str:
    pal = _resolve_palette(brief, force_mode="light")
    h_uri = _hero_uri(brief)
    mega_num = esc(str(brief["mega_stat"]))
    mega_lbl = esc(brief.get("mega_label") or brief.get("kicker") or "KEY MILESTONE")
    num_sz = 290 if len(mega_num) <= 4 else (220 if len(mega_num) <= 6 else 168)
    h1_sz = _poster_h1(brief.get("title", ""), max_px=106, min_px=74)
    items = brief["items"]
    rows = "".join(
        f'<div data-agenda-item style="background:{pal["surface"]};border:1px solid {pal["border"]};border-left:5px solid {pal["accent"]};border-radius:12px;padding:18px 24px;display:flex;justify-content:space-between;align-items:center;gap:16px;">'
        f'<div><div style="font-size:21px;font-weight:800;color:{pal["ink"]};margin-bottom:4px;">{_fields(it, "title")}</div>'
        f'<div style="font-size:16.5px;color:{pal["muted"]};">{_details(it)}</div></div>'
        f'<span style="font-family:var(--font-numeric);font-size:32px;font-weight:900;color:{pal["accent"]};flex-shrink:0;">{_when(it)}</span></div>'
        for it in items
    )
    qr = _qr_html(brief, size=104, caption_color="#FFFFFF")

    return f"""<!DOCTYPE html><html lang="zh-CN"><head><meta charset="UTF-8"><title>{esc(brief.get("title",""))}</title>
<style>{get_local_font_css()}{BASE_RESET}</style></head>
<body><div class="poster-canvas" style="background:{pal['bg']};color:{pal['ink']};padding:52px 60px;display:flex;flex-direction:column;gap:26px;">
  <div class="grain-overlay"></div>
  {_masthead_inline(brief, pal['ink'], pal['accent'], pal['border'])}
  <section style="position:relative;z-index:10;flex-shrink:0;padding:8px 0 4px;">
    <div data-slot="kicker" style="font-family:var(--font-mono);font-size:15px;font-weight:800;letter-spacing:0.24em;color:{pal['accent']};margin-bottom:4px;">{mega_lbl}</div>
    <div style="font-family:var(--font-numeric);font-variant-numeric:tabular-nums;font-size:{num_sz}px;font-weight:900;line-height:1.06;letter-spacing:-0.04em;color:{pal['accent']};">{mega_num}</div>
  </section>
  <section style="position:relative;z-index:10;flex-shrink:0;border-top:2.5px solid {pal['ink']};padding-top:20px;">
    <h1 style="font-family:var(--font-display);font-size:{h1_sz}px;font-weight:900;line-height:1.06;letter-spacing:-0.02em;text-wrap:balance;color:{pal['ink']};margin-bottom:12px;">{esc(brief.get("title",""))}</h1>
    <p style="font-size:22px;line-height:1.55;color:{pal['muted']};">{esc(brief.get("subtitle",""))}</p>
  </section>
  {f'<div style="position:relative;z-index:10;flex:1;min-height:320px;border-radius:18px;overflow:hidden;border:1.5px solid {pal["border"]};"><img src="{h_uri}" style="position:absolute;inset:0;width:100%;height:100%;object-fit:cover;display:block;"></div>' if h_uri else ''}
  {f'<section style="position:relative;z-index:10;flex-shrink:0;display:flex;flex-direction:column;gap:14px;">{rows}</section>' if rows else ''}
  <footer style="position:relative;z-index:10;flex-shrink:0;background:{pal['accent']};color:#FFFFFF;border-radius:16px;padding:24px 30px;display:grid;grid-template-columns:{'1fr auto' if qr else '1fr'};gap:24px;align-items:center;">
    <div>
      <div style="font-size:23px;font-weight:900;margin-bottom:6px;">{esc(brief.get("footer_title",""))}</div>
      {"".join(f'<p style="font-size:17px;opacity:0.9;line-height:1.5;">{esc(ln)}</p>' for ln in (brief.get("footer_lines") or []))}
    </div>
    {qr}
  </footer>
</div></body></html>"""


# ==============================================================================
# 5. DIAGONAL KINETIC (Clip-Path Slanted Hero + High-Energy Ribbon)
# ==============================================================================
def _render_diagonal_kinetic(brief: dict) -> str:
    pal = _resolve_palette(brief, force_mode="light")
    h_uri = _hero_uri(brief)
    h1_sz = _poster_h1(brief.get("title", ""), max_px=120, min_px=80)
    items = brief["items"]
    cards = "".join(
        f'<div data-agenda-item style="background:{pal["surface"]};border:1.5px solid {pal["border"]};border-top:5px solid {pal["accent"]};border-radius:14px;padding:20px 22px;">'
        f'<div style="font-family:var(--font-numeric);font-size:36px;font-weight:900;color:{pal["accent"]};line-height:1;margin-bottom:8px;">{_when(it)}</div>'
        f'<div style="font-size:20px;font-weight:800;color:{pal["ink"]};margin-bottom:6px;">{_fields(it, "title")}</div>'
        f'<div style="font-size:16px;color:{pal["muted"]};line-height:1.48;">{_details(it)}</div></div>'
        for it in items
    )
    qr = _qr_html(brief, size=104, caption_color="#FFFFFF")

    return f"""<!DOCTYPE html><html lang="zh-CN"><head><meta charset="UTF-8"><title>{esc(brief.get("title",""))}</title>
<style>{get_local_font_css()}{BASE_RESET}</style></head>
<body><div class="poster-canvas" style="background:{pal['bg']};color:{pal['ink']};display:flex;flex-direction:column;">
  <div class="grain-overlay"></div>
  <div style="position:relative;width:1080px;flex:1;min-height:760px;">
    <div style="position:absolute;inset:0;clip-path:polygon(0 0,100% 0,100% 85%,0 100%);overflow:hidden;">
      {f'<img src="{h_uri}" style="position:absolute;inset:0;width:100%;height:100%;object-fit:cover;">' if h_uri else f'<div style="width:100%;height:100%;background:{pal["accent"]};"></div>'}
      <div style="position:absolute;inset:0;background:linear-gradient(to bottom,rgba(0,0,0,0.28) 0%,rgba(0,0,0,0.05) 55%,rgba(0,0,0,0.22) 100%);"></div>
    </div>
    <div style="position:relative;z-index:10;padding:48px 58px;">
      {_masthead_inline({**brief, "badge": ""}, "#FFFFFF", "#FFFFFF", "rgba(255,255,255,0.45)")}
    </div>
    <div style="position:absolute;right:54px;bottom:34px;z-index:12;background:{pal['accent']};color:#FFFFFF;padding:12px 28px;border-radius:8px;transform:rotate(-3.5deg);font-family:var(--font-numeric);font-size:28px;font-weight:900;letter-spacing:0.14em;box-shadow:0 12px 28px rgba(0,0,0,0.18);">
      {esc(brief.get("badge") or brief.get("mega_stat") or "JOIN NOW")}
    </div>
  </div>
  <div style="padding:18px 58px 50px;flex-shrink:0;display:flex;flex-direction:column;gap:26px;position:relative;z-index:10;">
    <div>
      {f'<div data-slot="kicker" style="font-family:var(--font-mono);font-size:15px;font-weight:800;letter-spacing:0.26em;color:{pal["accent"]};margin-bottom:10px;">{esc(brief.get("kicker",""))}</div>' if brief.get("kicker") else ''}
      <h1 style="font-family:var(--font-display);font-size:{h1_sz}px;font-weight:900;line-height:1.05;letter-spacing:-0.02em;text-wrap:balance;color:{pal['ink']};margin-bottom:14px;">{esc(brief.get("title",""))}</h1>
      <p style="font-size:22px;line-height:1.55;color:{pal['muted']};">{esc(brief.get("subtitle",""))}</p>
    </div>
    {f'<div style="display:grid;grid-template-columns:repeat({len(items)},1fr);gap:16px;">{cards}</div>' if cards else ''}
    <footer style="background:#111315;color:#FFFFFF;border-radius:16px;padding:22px 30px;display:grid;grid-template-columns:{'1fr auto' if qr else '1fr'};gap:24px;align-items:center;border-left:8px solid {pal['accent']};">
      <div>
        <div style="font-size:22px;font-weight:900;margin-bottom:6px;">{esc(brief.get("footer_title",""))}</div>
        {"".join(f'<p style="font-size:17px;opacity:0.86;line-height:1.5;">{esc(ln)}</p>' for ln in (brief.get("footer_lines") or []))}
      </div>
      {qr}
    </footer>
  </div>
</div></body></html>"""


# ==============================================================================
# 7. CEREMONIAL CENTER (Fine-Art Double Frame + Centered Serif Elegance)
# ==============================================================================
def _render_ceremonial_center(brief: dict) -> str:
    pal = _resolve_palette(brief)
    h_uri = _hero_uri(brief)
    h1_sz = _poster_h1(brief.get("title", ""), max_px=112, min_px=76)
    items = brief["items"]
    rows = "".join(
        f'<div data-agenda-item style="padding:14px 0;border-bottom:1px solid {pal["border"]};text-align:center;">'
        f'<div style="font-family:var(--font-numeric);font-size:16px;font-weight:700;letter-spacing:0.2em;color:{pal["accent"]};margin-bottom:4px;">{_when(it)}</div>'
        f'<div style="font-family:var(--font-serif);font-size:23px;font-weight:800;color:{pal["ink"]};">{_fields(it, "title")}</div>'
        f'<div style="font-size:16.5px;color:{pal["muted"]};margin-top:3px;">{_details(it)}</div></div>'
        for it in items
    )
    qr = _qr_html(brief, size=98, caption_color=pal["ink"], border_css=f"border:1px solid {pal['border']};")

    return f"""<!DOCTYPE html><html lang="zh-CN"><head><meta charset="UTF-8"><title>{esc(brief.get("title",""))}</title>
<style>{get_local_font_css()}{BASE_RESET}</style></head>
<body><div class="poster-canvas" style="background:{pal['bg']};color:{pal['ink']};padding:76px 84px;display:flex;flex-direction:column;align-items:center;text-align:center;gap:28px;">
  <div class="grain-overlay"></div>
  <div style="position:absolute;inset:32px;border:1.5px solid {pal['accent']};opacity:0.45;pointer-events:none;z-index:20;"></div>
  <div style="position:absolute;inset:42px;border:1px solid {pal['border']};pointer-events:none;z-index:20;"></div>
  <div style="position:relative;z-index:10;display:flex;flex-direction:column;align-items:center;gap:8px;">
    {f'<div data-slot="brand_mark">{render_brand_mark_html(brief.get("brand_mark",""), accent=pal["accent"], dark_bg=bool(pal.get("dark")), use_brand_logo=bool(brief.get("use_brand_logo", False)), brand_id=brief.get("brand_id"), text_font_css="var(--font-numeric)", text_size_px=32)}</div>' if (brief.get("brand_mark") or brief.get("use_brand_logo")) else ''}
    <div data-slot="org_name" style="font-size:18px;font-weight:700;letter-spacing:0.18em;color:{pal['muted']};">{esc(brief.get("org_name",""))}</div>
  </div>
  {f'<div style="width:100%;flex:1;min-height:460px;border-radius:10px;overflow:hidden;border:1px solid {pal["border"]};position:relative;z-index:10;"><img src="{h_uri}" style="position:absolute;inset:0;width:100%;height:100%;object-fit:cover;display:block;"></div>' if h_uri else ''}
  <section style="position:relative;z-index:10;flex-shrink:0;max-width:860px;">
    {f'<div data-slot="kicker" style="font-family:var(--font-mono);font-size:14px;font-weight:700;letter-spacing:0.32em;color:{pal["accent"]};margin-bottom:14px;">{esc(brief.get("kicker",""))}</div>' if brief.get("kicker") else ''}
    <h1 style="font-family:var(--font-serif);font-size:{h1_sz}px;font-weight:900;line-height:1.1;letter-spacing:0.02em;text-wrap:balance;color:{pal['ink']};margin-bottom:16px;">{esc(brief.get("title",""))}</h1>
    <p style="font-size:21px;line-height:1.62;color:{pal['muted']};">{esc(brief.get("subtitle",""))}</p>
  </section>
  {f'<section style="position:relative;z-index:10;flex-shrink:0;width:100%;max-width:780px;border-top:1px solid {pal["border"]};">{rows}</section>' if rows else ''}
  <footer style="position:relative;z-index:10;flex-shrink:0;display:flex;flex-direction:column;align-items:center;gap:12px;">
    {qr}
    <div style="font-family:var(--font-serif);font-size:20px;font-weight:800;color:{pal['ink']};">{esc(brief.get("footer_title",""))}</div>
    {"".join(f'<p style="font-size:16px;color:{pal["muted"]};">{esc(ln)}</p>' for ln in (brief.get("footer_lines") or []))}
  </footer>
</div></body></html>"""


RENDERERS = {
    "full_bleed_overlay": _render_full_bleed_overlay,
    "editorial_magazine": _render_editorial_magazine,
    "vertical_oriental": _render_vertical_oriental,
    "mega_number": _render_mega_number,
    "diagonal_kinetic": _render_diagonal_kinetic,
    "ceremonial_center": _render_ceremonial_center,
}


def _normalize_brief(brief: dict) -> dict:
    """Backward-compatible normalization for alternate field names (e.g. list_items, footer.lines)."""
    norm = dict(brief)
    if not norm.get("items") and isinstance(norm.get("list_items"), list):
        norm["items"] = norm["list_items"]
    footer = norm.get("footer")
    if isinstance(footer, dict):
        if not norm.get("footer_title") and footer.get("title"):
            norm["footer_title"] = footer["title"]
        if not norm.get("footer_lines") and isinstance(footer.get("lines"), list):
            norm["footer_lines"] = footer["lines"]
    return norm


def render_archetype_to_html(brief: dict, archetype: str | None = None) -> str:
    norm = _normalize_brief(brief)
    arch = archetype or norm.get("archetype") or "full_bleed_overlay"
    norm["items"] = agenda_items(norm)
    if arch == "mega_number" and not has_mega_stat(norm):
        raise ValueError("MISSING_MEGA_STAT: select an archetype without a core number")
    if arch not in RENDERERS:
        raise ValueError("UNKNOWN_ARCHETYPE")
    fn = RENDERERS[arch]
    html_out = fn(norm)
    hp = str(norm.get("hero_path") or "").strip()
    if hp and not Path(hp).exists():
        marker = f'<div data-missing-asset="{esc(hp)}" data-slot="hero_path" style="display:none;"></div>'
        html_out = html_out.replace("</body>", f"{marker}</body>", 1)
    return html_out


def main():
    parser = argparse.ArgumentParser(description="Render Poster Brief with Named Layout Archetype")
    parser.add_argument("brief_json", type=Path)
    parser.add_argument("output_html", type=Path)
    parser.add_argument("--archetype", choices=ARCHETYPES, default=None)
    args = parser.parse_args()
    brief = json.loads(args.brief_json.read_text(encoding="utf-8"))
    html_out = render_archetype_to_html(brief, archetype=args.archetype)
    args.output_html.parent.mkdir(parents=True, exist_ok=True)
    args.output_html.write_text(html_out, encoding="utf-8")
    print(f"Rendered archetype '{args.archetype or brief.get('archetype','full_bleed_overlay')}' -> {args.output_html}")


if __name__ == "__main__":
    main()
