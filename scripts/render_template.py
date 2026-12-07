#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Parameterized Self-Contained HTML Poster Template Engine (Zero Third-Party Dependencies).
Supports:
- All 8 BYD enterprise office scenarios with 100% inline CSS
- Dynamic list scaling (auto-switches fixed-9-16 -> auto-long when items exceed single-page capacity)
- Optional QR Code slot (inline scannable SVG from URL, local image path, or clean QR-free colophon footer)
- Pluggable Dual Visual Kernels: Kernel A (Pure-Frontend Graphic Craft) & Kernel B (Hybrid AI Hero with auto-fallback)
- Theme token overrides (--accent, --bg, --surface)
"""
import argparse
import html as html_lib
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from make_qrcode import generate_qr_svg
from font_loader import get_local_font_css
from brand_vi import get_brand_palette, render_brand_mark_html

BASE_CSS = """
*, *::before, *::after { box-sizing: border-box; margin: 0; padding: 0; }
:root {
  --font-sans: "Bahnschrift", "Noto Sans", "Microsoft YaHei UI", "Microsoft YaHei", "DengXian", "SimHei", sans-serif;
  --font-serif: "Noto Serif", "Georgia", "SimSun", "Songti SC", serif;
  --font-mono: "Consolas", "Bahnschrift", monospace;
}
html, body {
  width: 1080px; margin: 0; padding: 0; overflow-x: hidden;
  -webkit-font-smoothing: antialiased; text-rendering: geometricPrecision;
  font-family: var(--font-sans); font-kerning: normal; font-feature-settings: "palt" 1, "kern" 1;
}
.poster-canvas {
  position: relative; width: 1080px; min-height: 1920px; overflow: hidden;
  display: flex; flex-direction: column; justify-content: space-between;
}
.poster-canvas.fixed-9-16 { height: 1920px; }
.poster-canvas.auto-long { height: auto; min-height: 1920px; }
.grain-overlay {
  position: absolute; inset: 0; pointer-events: none; z-index: 50; opacity: 0.038; mix-blend-mode: overlay;
  background-image: url("data:image/svg+xml,%3Csvg viewBox='0 0 256 256' xmlns='http://www.w3.org/2000/svg'%3E%3Cfilter id='n'%3E%3CfeTurbulence type='fractalNoise' baseFrequency='0.82' numOctaves='3' stitchTiles='stitch'/%3E%3C/filter%3E%3Crect width='100%25' height='100%25' filter='url(%23n)'/%3E%3C/svg%3E");
}
.bg-grid-lines {
  position: absolute; inset: 0; pointer-events: none;
  background-size: 84px 84px;
  background-image:
    linear-gradient(to right, var(--grid-color, rgba(255,255,255,0.05)) 1px, transparent 1px),
    linear-gradient(to bottom, var(--grid-color, rgba(255,255,255,0.05)) 1px, transparent 1px);
}
.bg-dot-matrix {
  position: absolute; inset: 0; pointer-events: none;
  background-size: 30px 30px;
  background-image: radial-gradient(var(--dot-color, rgba(255,184,0,0.14)) 1.2px, transparent 1.2px);
}
.bleed-watermark {
  position: absolute; font-family: "Bahnschrift", "Impact", sans-serif;
  font-weight: 900; line-height: 0.85; letter-spacing: -0.03em; color: transparent;
  -webkit-text-stroke: 2px var(--wm-stroke, rgba(255,255,255,0.07));
  pointer-events: none; user-select: none; white-space: nowrap; z-index: 1;
}
.hazard-stripe {
  height: 20px; width: 100%; flex-shrink: 0; z-index: 20;
  background: repeating-linear-gradient(-45deg, #FFB800, #FFB800 18px, #0B1320 18px, #0B1320 36px);
}
.reg-mark { position: absolute; width: 18px; height: 18px; pointer-events: none; z-index: 20; }
.reg-mark::before, .reg-mark::after { content: ""; position: absolute; background: currentColor; opacity: 0.4; }
.reg-mark::before { top: 8px; left: 0; width: 18px; height: 1.5px; }
.reg-mark::after  { top: 0; left: 8px; width: 1.5px; height: 18px; }
.reg-tl { top: 34px; left: 34px; } .reg-tr { top: 34px; right: 34px; }
.reg-bl { bottom: 34px; left: 34px; } .reg-br { bottom: 34px; right: 34px; }
"""

SCENARIO_PROFILES = {
    "01_external_recruitment": {
        "mode": "light_swiss",
        "bg": "#F3F1EC", "surface": "#FFFFFF", "ink": "#111315", "muted": "#4B5058",
        "accent": "#D61F2C", "accent2": "#111315", "grid": "rgba(17,19,21,0.06)",
        "wm": "2026", "wm_stroke": "rgba(17,19,21,0.065)", "max_fixed_items": 3,
        "footer_bg": "#111315", "footer_ink": "#F3F1EC",
    },
    "02_internal_recruitment": {
        "mode": "light_bento",
        "bg": "#F2F5FA", "surface": "#FFFFFF", "ink": "#0F172A", "muted": "#475569",
        "accent": "#0052D9", "accent2": "#D61F2C", "grid": "rgba(0,82,217,0.055)",
        "wm": "MOVE", "wm_stroke": "rgba(0,82,217,0.075)", "max_fixed_items": 3,
        "footer_bg": "#0F172A", "footer_ink": "#F8FAFC",
    },
    "03_event_agenda": {
        "mode": "dark_timeline",
        "bg": "#070A12", "surface": "rgba(15,23,42,0.82)", "ink": "#F8FAFC", "muted": "#94A3B8",
        "accent": "#00E5FF", "accent2": "#3B82F6", "grid": "rgba(148,163,184,0.06)",
        "wm": "AGENT", "wm_stroke": "rgba(56,189,248,0.075)", "max_fixed_items": 5,
        "footer_bg": "rgba(14,165,233,0.16)", "footer_ink": "#F8FAFC",
    },
    "04_invitation": {
        "mode": "luxury_gold",
        "bg": "#0E0D0B", "surface": "rgba(229,195,132,0.05)", "ink": "#F5EFE6", "muted": "#C8BEA8",
        "accent": "#E5C384", "accent2": "#B88E4A", "grid": "transparent",
        "wm": "", "wm_stroke": "transparent", "max_fixed_items": 3,
        "footer_bg": "transparent", "footer_ink": "#F5EFE6",
    },
    "05_training_promo": {
        "mode": "academy_grid",
        "bg": "#F6F7FA", "surface": "#FFFFFF", "ink": "#0B192C", "muted": "#475569",
        "accent": "#0052D9", "accent2": "#D61F2C", "grid": "rgba(11,25,44,0.055)",
        "wm": "LEARN", "wm_stroke": "rgba(0,82,217,0.06)", "max_fixed_items": 4,
        "footer_bg": "#0B192C", "footer_ink": "#FFFFFF",
    },
    "06_product_launch": {
        "mode": "dark_keynote",
        "bg": "#050811", "surface": "rgba(15,23,42,0.86)", "ink": "#F8FAFC", "muted": "#94A3B8",
        "accent": "#38BDF8", "accent2": "#0052D9", "grid": "rgba(148,163,184,0.055)",
        "wm": "V2.0", "wm_stroke": "rgba(56,189,248,0.08)", "max_fixed_items": 4,
        "footer_bg": "linear-gradient(135deg,#0052D9,#0284C7)", "footer_ink": "#FFFFFF",
    },
    "07_security_compliance": {
        "mode": "constructivist_hazard",
        "bg": "#0B1320", "surface": "#131F33", "ink": "#F8FAFC", "muted": "#B6C2D4",
        "accent": "#FFB800", "accent2": "#EF4444", "grid": "transparent",
        "wm": "SAFE", "wm_stroke": "rgba(255,184,0,0.06)", "max_fixed_items": 4,
        "footer_bg": "#F8FAFC", "footer_ink": "#0B1320",
    },
    "08_event_recruitment": {
        "mode": "kinetic_crimson",
        "bg": "#0B0C10", "surface": "#14161F", "ink": "#F8FAFC", "muted": "#CBD5E1",
        "accent": "#D61F2C", "accent2": "#FFB800", "grid": "rgba(255,255,255,0.045)",
        "wm": "AI", "wm_stroke": "rgba(214,31,44,0.14)", "max_fixed_items": 4,
        "footer_bg": "#D61F2C", "footer_ink": "#FFFFFF",
    },
}


def esc(val) -> str:
    return html_lib.escape(str(val or ""), quote=True)


def adaptive_h1_size(title: str, two_col: bool = True) -> int:
    """Computes poster-grade H1 size with CJK visual width and balanced wrapping."""
    units = sum(1.0 if ord(ch) > 127 else 0.56 for ch in str(title or ""))
    if two_col:
        if units <= 7.0:
            return 92
        if units <= 10.0:
            return 78
        if units <= 13.0:
            return 68
        return 60
    else:
        if units <= 7.5:
            return 120
        if units <= 10.5:
            return 102
        if units <= 14.5:
            return 88
        return 76


def build_qr_block(qrcode_cfg: dict, fg_color: str = "#111315") -> str:
    if not qrcode_cfg or not qrcode_cfg.get("enabled"):
        return ""
    src_type = qrcode_cfg.get("source_type", "url")
    val = (qrcode_cfg.get("value") or qrcode_cfg.get("url") or "").strip()
    caption = esc(qrcode_cfg.get("caption", "扫码查看详情"))
    if not val:
        return ""
    if src_type == "url":
        svg = generate_qr_svg(val, fg=fg_color, bg="#FFFFFF", border=2)
        inner = svg
    else:
        inner = f'<img src="{esc(val)}" alt="QR" style="width:100%;height:100%;object-fit:contain;display:block;">'
    return f"""
    <div style="display:flex;flex-direction:column;align-items:center;gap:8px;flex-shrink:0;">
      <div style="width:128px;height:128px;background:#FFFFFF;padding:8px;border-radius:10px;border:1.5px solid rgba(0,0,0,0.08);">
        {inner}
      </div>
      <span style="font-size:15px;font-weight:700;letter-spacing:0.06em;opacity:0.9;">{caption}</span>
    </div>
    """


def parametric_svg_for_scenario(scenario_id: str, accent: str, accent2: str) -> str:
    if scenario_id == "01_external_recruitment":
        return f"""<svg width="260" height="260" viewBox="0 0 310 310" xmlns="http://www.w3.org/2000/svg">
          <circle cx="155" cy="155" r="142" fill="none" stroke="#111315" stroke-width="2"/>
          <circle cx="155" cy="155" r="106" fill="none" stroke="#111315" stroke-width="1.5" stroke-dasharray="6 6"/>
          <path d="M155 13 A142 142 0 0 1 297 155 L155 155 Z" fill="{accent}"/>
          <circle cx="155" cy="155" r="60" fill="#111315"/><circle cx="155" cy="155" r="22" fill="#F3F1EC"/>
          <line x1="0" y1="155" x2="310" y2="155" stroke="#111315" stroke-width="2"/>
          <line x1="155" y1="0" x2="155" y2="310" stroke="#111315" stroke-width="2"/>
        </svg>"""
    if scenario_id == "02_internal_recruitment":
        return f"""<svg width="240" height="240" viewBox="0 0 268 268" xmlns="http://www.w3.org/2000/svg">
          <rect x="14" y="14" width="240" height="240" rx="26" fill="#FFFFFF" stroke="#D9E2F2" stroke-width="2"/>
          <path d="M52 206 C86 188, 114 134, 212 66" fill="none" stroke="{accent}" stroke-width="10" stroke-linecap="round"/>
          <path d="M52 170 C92 152, 128 112, 184 66" fill="none" stroke="{accent2}" stroke-width="6" stroke-linecap="round" stroke-dasharray="12 10"/>
          <polygon points="218,60 192,62 208,82" fill="{accent}"/>
          <circle cx="52" cy="206" r="10" fill="#0F172A"/>
          <circle cx="132" cy="134" r="12" fill="#FFFFFF" stroke="{accent}" stroke-width="5"/>
        </svg>"""
    if scenario_id == "03_event_agenda":
        return f"""<svg width="240" height="240" viewBox="0 0 286 286" xmlns="http://www.w3.org/2000/svg">
          <circle cx="143" cy="143" r="130" fill="none" stroke="rgba(56,189,248,0.22)" stroke-width="1.5"/>
          <circle cx="143" cy="143" r="98" fill="none" stroke="{accent}" stroke-width="2" stroke-dasharray="10 8"/>
          <circle cx="143" cy="143" r="62" fill="rgba(14,165,233,0.12)" stroke="{accent}" stroke-width="1.8"/>
          <polygon points="143,45 228,192 58,192" fill="none" stroke="rgba(165,243,252,0.55)" stroke-width="1.5"/>
          <polygon points="143,241 228,94 58,94" fill="none" stroke="rgba(99,102,241,0.55)" stroke-width="1.5"/>
          <circle cx="143" cy="143" r="16" fill="{accent}"/>
        </svg>"""
    if scenario_id == "04_invitation":
        return f"""<svg width="190" height="190" viewBox="0 0 210 210" xmlns="http://www.w3.org/2000/svg">
          <circle cx="105" cy="105" r="92" fill="none" stroke="{accent}" stroke-width="1.2" opacity="0.7"/>
          <circle cx="105" cy="105" r="68" fill="none" stroke="{accent}" stroke-width="1" stroke-dasharray="4 5" opacity="0.65"/>
          <line x1="105" y1="6" x2="105" y2="204" stroke="{accent}" stroke-width="1.2" opacity="0.5"/>
          <line x1="6" y1="105" x2="204" y2="105" stroke="{accent}" stroke-width="1.2" opacity="0.5"/>
          <polygon points="105,36 121,89 174,105 121,121 105,174 89,121 36,105 89,89" fill="{accent}"/>
          <circle cx="105" cy="105" r="9" fill="#0E0D0B"/>
        </svg>"""
    if scenario_id == "07_security_compliance":
        return f"""<svg width="236" height="252" viewBox="0 0 270 290" xmlns="http://www.w3.org/2000/svg">
          <path d="M135 16 L248 58 L248 144 C248 212 198 256 135 276 C72 256 22 212 22 144 L22 58 Z" fill="#131F33" stroke="{accent}" stroke-width="4"/>
          <path d="M135 38 L226 72 L226 142 C226 196 185 234 135 252 C85 234 44 196 44 142 L44 72 Z" fill="none" stroke="rgba(255,184,0,0.35)" stroke-width="2" stroke-dasharray="8 6"/>
          <rect x="97" y="128" width="76" height="64" rx="8" fill="{accent}"/>
          <path d="M111 128 L111 104 A24 24 0 0 1 159 104 L159 128" fill="none" stroke="{accent}" stroke-width="10" stroke-linecap="round"/>
          <circle cx="135" cy="154" r="9" fill="#0B1320"/><rect x="131" y="158" width="8" height="18" rx="3" fill="#0B1320"/>
        </svg>"""
    return f"""<svg width="248" height="248" viewBox="0 0 248 248" xmlns="http://www.w3.org/2000/svg">
      <polygon points="124,18 222,74 222,174 124,230 26,174 26,74" fill="rgba(56,189,248,0.08)" stroke="{accent}" stroke-width="2"/>
      <polygon points="124,54 190,92 190,158 124,196 58,158 58,92" fill="rgba(56,189,248,0.16)" stroke="{accent}" stroke-width="2"/>
      <circle cx="124" cy="124" r="24" fill="{accent}"/>
    </svg>"""


def render_state_to_html(state: dict) -> str:
    scenario_id = state.get("scenario_id") or state.get("scenario") or "01_external_recruitment"
    prof = dict(SCENARIO_PROFILES.get(scenario_id, SCENARIO_PROFILES["01_external_recruitment"]))

    brand = state.get("brand") or {}
    brand_mark_raw = str(brand.get("brand_mark", "") or "")
    brand_mark = esc(brand_mark_raw)
    org_name = esc(brand.get("org_name", ""))
    badge = esc(brand.get("badge", ""))

    # Optional Opt-In Enterprise Brand VI Palette (disabled by default)
    is_dark_default = prof["mode"] in ("dark_timeline", "luxury_gold", "dark_keynote", "constructivist_hazard", "kinetic_crimson")
    if brand.get("use_brand_palette"):
        bp = get_brand_palette(brand.get("brand_id") or brand_mark_raw, dark=bool(brand.get("brand_palette_dark", is_dark_default)))
        if bp:
            for k in ("bg", "surface", "ink", "muted", "accent", "accent2"):
                if bp.get(k):
                    prof[k] = bp[k]

    # Apply theme token overrides
    overrides = (state.get("visual_assets") or {}).get("theme_tokens") or {}
    for k in ("bg", "surface", "ink", "muted", "accent", "accent2"):
        if overrides.get(k):
            prof[k] = overrides[k]

    content = state.get("content") or {}
    kicker = esc(content.get("kicker") or content.get("eyebrow") or "")
    title = esc(content.get("title", ""))
    subtitle = esc(content.get("subtitle", ""))
    tags = content.get("tags") or content.get("meta_tags") or []
    meta_items = content.get("meta_items") or []
    list_items = content.get("list_items") or []
    footer_info = content.get("footer") or (
        {"title": content.get("footer_title", ""), "lines": content.get("footer_lines") or []}
        if (content.get("footer_title") or content.get("footer_lines"))
        else {}
    )

    # Dynamic canvas height decision
    height_mode = (state.get("canvas") or {}).get("height_mode", "auto")
    if height_mode == "auto":
        canvas_cls = "auto-long" if len(list_items) > prof["max_fixed_items"] else "fixed-9-16"
    elif height_mode == "auto_long":
        canvas_cls = "auto-long"
    else:
        canvas_cls = "fixed-9-16"

    # Pluggable Dual Visual Kernel check (Phase 2 hybrid hero with auto-fallback to Kernel A)
    visual_kernel = state.get("visual_kernel", "pure_frontend")
    hero_path = (state.get("visual_assets") or {}).get("hero_path")
    use_hero_img = bool(visual_kernel == "hybrid_ai_visual" and hero_path)

    is_dark = prof["mode"] in ("dark_timeline", "luxury_gold", "dark_keynote", "constructivist_hazard", "kinetic_crimson")
    qr_block = build_qr_block(state.get("qrcode") or {}, fg_color="#0B1320")

    # Build Hero Section
    if use_hero_img:
        hero_bg_html = f"""
        <div style="position:absolute;top:0;left:0;width:1080px;height:620px;z-index:1;overflow:hidden;">
          <img src="{esc(hero_path)}" alt="Hero Visual" style="width:100%;height:100%;object-fit:cover;">
          <div style="position:absolute;inset:0;background:linear-gradient(to bottom, rgba(0,0,0,0.45) 0%, rgba(0,0,0,0.08) 32%, {prof['bg']} 96%);"></div>
        </div>
        """
        hero_section = f"""
        <div style="height:330px;"></div>
        <section style="position:relative;z-index:5;text-align:{'center' if scenario_id in ('04_invitation','06_product_launch','07_security_compliance') else 'left'};padding-bottom:20px;">
          <div style="font-family:var(--font-mono);font-size:17px;font-weight:700;letter-spacing:0.24em;color:{prof['accent']};margin-bottom:12px;">{kicker}</div>
          <h1 style="font-size:{adaptive_h1_size(content.get('title',''), two_col=False)}px;font-weight:900;line-height:1.06;letter-spacing:-0.02em;text-wrap:balance;color:{prof['ink']};margin-bottom:18px;font-family:{'var(--font-serif)' if scenario_id=='04_invitation' else 'var(--font-display)'};">{title}</h1>
          <p style="font-size:22px;line-height:1.55;color:{prof['muted']};">{subtitle}</p>
        </section>
        """
    else:
        hero_bg_html = ""
        svg_art = parametric_svg_for_scenario(scenario_id, prof["accent"], prof["accent2"])
        if scenario_id in ("04_invitation", "06_product_launch"):
            hero_section = f"""
            <section style="position:relative;z-index:5;display:flex;flex-direction:column;align-items:center;text-align:center;gap:14px;padding:18px 0;">
              {svg_art}
              <div style="font-family:var(--font-mono);font-size:17px;font-weight:700;letter-spacing:0.28em;color:{prof['accent']};">{kicker}</div>
              <h1 style="font-size:{adaptive_h1_size(content.get('title',''), two_col=False)}px;font-weight:900;line-height:1.08;letter-spacing:-0.02em;text-wrap:balance;color:{prof['ink']};font-family:{'var(--font-serif)' if scenario_id=='04_invitation' else 'var(--font-display)'};">{title}</h1>
              <p style="font-size:22px;line-height:1.55;color:{prof['muted']};max-width:860px;">{subtitle}</p>
            </section>
            """
        else:
            hero_section = f"""
            <section style="position:relative;z-index:5;display:grid;grid-template-columns:1.42fr 0.58fr;gap:20px;align-items:center;padding:24px 0 20px;border-bottom:1.5px solid {'rgba(255,255,255,0.14)' if is_dark else '#D1CEC7'};">
              <div>
                <div style="font-family:var(--font-mono);font-size:17px;font-weight:700;letter-spacing:0.24em;color:{prof['accent']};margin-bottom:12px;">{kicker}</div>
                <h1 style="font-size:{adaptive_h1_size(content.get('title',''), two_col=True)}px;font-weight:900;line-height:1.08;letter-spacing:-0.02em;text-wrap:balance;color:{prof['ink']};margin-bottom:16px;font-family:var(--font-display);">{title}</h1>
                <p style="font-size:22px;line-height:1.55;color:{prof['muted']};">{subtitle}</p>
              </div>
              <div style="display:flex;justify-content:flex-end;">{svg_art}</div>
            </section>
            """

    # Tags Strip (optional)
    tags_html = ""
    if tags:
        chips = []
        for idx, t in enumerate(tags):
            bg_c = prof["accent"] if idx == 0 else prof["surface"]
            fg_c = "#FFFFFF" if idx == 0 else prof["ink"]
            bd_c = prof["accent"] if idx == 0 else ("rgba(255,255,255,0.2)" if is_dark else prof["ink"])
            chips.append(f'<span style="padding:8px 18px;font-size:19px;font-weight:700;background:{bg_c};color:{fg_c};border:1.5px solid {bd_c};border-radius:6px;">{esc(t)}</span>')
        tags_html = f'<section style="position:relative;z-index:5;display:flex;gap:12px;flex-wrap:wrap;padding:16px 0;">{"".join(chips)}</section>'

    # Meta Bento Strip (optional)
    meta_html = ""
    if meta_items:
        cols = min(3, len(meta_items))
        cells = []
        for m in meta_items:
            cells.append(f"""
            <div style="background:{prof['surface']};border:1px solid {'rgba(255,255,255,0.14)' if is_dark else '#D8DFEC'};border-radius:14px;padding:18px 22px;">
              <div style="font-family:var(--font-mono);font-size:14px;font-weight:700;letter-spacing:0.16em;color:{prof['accent']};margin-bottom:6px;">{esc(m.get('label',''))}</div>
              <div style="font-size:22px;font-weight:800;color:{prof['ink']};">{esc(m.get('value',''))}</div>
              <div style="font-size:17px;color:{prof['muted']};margin-top:4px;">{esc(m.get('sub',''))}</div>
            </div>
            """)
        meta_html = f'<section style="position:relative;z-index:5;display:grid;grid-template-columns:repeat({cols},1fr);gap:16px;margin:14px 0;">{"".join(cells)}</section>'

    # Main Content List (Timeline vs 2x2 Grid vs Numbered Cards)
    list_html = ""
    expand_list = (canvas_cls == "fixed-9-16" and not use_hero_img)
    if list_items:
        if scenario_id == "03_event_agenda":
            rows = []
            for item in list_items:
                rows.append(f"""
                <div style="display:grid;grid-template-columns:162px 22px 1fr;gap:12px;align-items:start;">
                  <div style="font-family:'Bahnschrift',monospace;font-size:22px;font-weight:700;color:{prof['accent']};padding-top:3px;">{esc(item.get('time',''))}</div>
                  <div style="display:flex;flex-direction:column;align-items:center;padding-top:9px;">
                    <span style="width:11px;height:11px;border-radius:50%;background:{prof['accent']};box-shadow:0 0 10px {prof['accent']};"></span>
                    <span style="width:2px;height:44px;background:rgba(56,189,248,0.28);margin-top:6px;"></span>
                  </div>
                  <div>
                    <div style="font-size:23px;font-weight:800;color:{prof['ink']};line-height:1.36;margin-bottom:4px;">{esc(item.get('title',''))}</div>
                    <div style="font-size:18.5px;color:{prof['muted']};">{esc(item.get('meta',''))}</div>
                  </div>
                </div>
                """)
            tl_flex = "flex:1;justify-content:space-evenly;" if expand_list else ""
            list_html = f"""
            <section style="position:relative;z-index:5;background:{prof['surface']};border:1px solid rgba(56,189,248,0.24);border-radius:20px;padding:30px 34px;margin:14px 0;display:flex;flex-direction:column;gap:16px;{tl_flex}">
              {"".join(rows)}
            </section>
            """
        elif scenario_id in ("05_training_promo", "06_product_launch", "07_security_compliance"):
            cards = []
            for idx, item in enumerate(list_items, 1):
                top_bar = prof["accent2"] if (scenario_id == "07_security_compliance" and idx <= 2) else prof["accent"]
                span_full = "grid-column:1 / -1;" if (len(list_items) % 2 == 1 and idx == len(list_items)) else ""
                cards.append(f"""
                <div style="background:{prof['surface']};border:1.5px solid {'rgba(255,255,255,0.14)' if is_dark else '#D8E1EE'};border-top:5px solid {top_bar};border-radius:14px;padding:28px 28px;display:flex;flex-direction:column;justify-content:center;{span_full}">
                  <div style="display:flex;justify-content:space-between;align-items:center;margin-bottom:12px;">
                    <span style="font-family:'Bahnschrift',sans-serif;font-size:44px;font-weight:900;color:{top_bar};line-height:1;">0{idx}</span>
                    <span style="font-family:var(--font-mono);font-size:14px;font-weight:700;color:{top_bar};letter-spacing:0.1em;">{esc(item.get('badge',''))}</span>
                  </div>
                  <h3 style="font-size:26px;font-weight:800;color:{prof['ink']};margin-bottom:10px;line-height:1.3;">{esc(item.get('title',''))}</h3>
                  <p style="font-size:19px;line-height:1.6;color:{prof['muted']};">{esc(item.get('desc',''))}</p>
                </div>
                """)
            grid_flex = "flex:1;align-content:stretch;" if expand_list else ""
            list_html = f'<section style="position:relative;z-index:5;display:grid;grid-template-columns:1fr 1fr;gap:20px;margin:14px 0;{grid_flex}">{"".join(cards)}</section>'
        else:
            cards = []
            card_flex = "flex:1;align-content:center;" if expand_list else ""
            for idx, item in enumerate(list_items, 1):
                cards.append(f"""
                <div style="background:{prof['surface']};border:1px solid {'rgba(255,255,255,0.14)' if is_dark else '#DDD8CE'};border-left:6px solid {prof['accent']};border-radius:12px;padding:26px 28px;display:grid;grid-template-columns:68px 1fr;gap:14px;align-items:center;{card_flex}">
                  <div style="font-family:'Bahnschrift',sans-serif;font-size:48px;font-weight:900;color:{prof['accent']};line-height:0.95;">0{idx}</div>
                  <div>
                    <div style="display:flex;justify-content:space-between;align-items:center;margin-bottom:8px;gap:12px;">
                      <h3 style="font-size:28px;font-weight:800;color:{prof['ink']};">{esc(item.get('title',''))}</h3>
                      <span style="font-family:var(--font-mono);font-size:16px;font-weight:700;background:{'rgba(255,255,255,0.1)' if is_dark else '#EFECE6'};color:{prof['ink']};padding:5px 12px;border-radius:6px;white-space:nowrap;">{esc(item.get('meta',''))}</span>
                    </div>
                    <p style="font-size:20px;line-height:1.58;color:{prof['muted']};">{esc(item.get('desc',''))}</p>
                  </div>
                </div>
                """)
            col_flex = "flex:1;" if expand_list else ""
            list_html = f'<section style="position:relative;z-index:5;display:flex;flex-direction:column;gap:18px;margin:14px 0;{col_flex}">{"".join(cards)}</section>'

    # Footer (Adaptive QR vs QR-Free Colophon; omit completely if both footer content and QR are empty)
    ft_title = esc(footer_info.get("title", ""))
    ft_lines = footer_info.get("lines") or []
    ft_badge = esc(footer_info.get("badge_text", ""))
    ft_lines_html = "".join(f'<p style="font-size:19px;line-height:1.6;opacity:0.88;">{esc(ln)}</p>' for ln in ft_lines)

    if qr_block:
        ft_right = qr_block
    elif ft_badge:
        ft_right = f'<div style="border-left:2px solid rgba(255,255,255,0.28);padding-left:24px;text-align:right;flex-shrink:0;"><div style="font-size:22px;font-weight:900;">{ft_badge}</div></div>'
    else:
        ft_right = ""

    if ft_title or ft_lines_html or ft_right:
        ft_cols = "1fr auto" if ft_right else "1fr"
        footer_html = f"""
    <footer style="position:relative;z-index:5;background:{prof['footer_bg']};color:{prof['footer_ink']};border-radius:16px;padding:26px 34px;display:grid;grid-template-columns:{ft_cols};gap:28px;align-items:center;border:1px solid {'rgba(255,255,255,0.18)' if is_dark else 'rgba(0,0,0,0.08)'};margin-top:auto;">
      <div>
        {f'<h3 style="font-size:25px;font-weight:900;margin-bottom:8px;">{ft_title}</h3>' if ft_title else ''}
        {ft_lines_html}
      </div>
      {ft_right}
    </footer>
    """
    else:
        footer_html = ""

    # Header (100% Dynamic Multi-BU Masthead: only render what user/BU actually specifies)
    header_left_parts = []
    bm_html = render_brand_mark_html(
        brand_mark_raw,
        accent="#D61F2C" if not is_dark else prof["accent"],
        dark_bg=is_dark,
        use_brand_logo=bool(brand.get("use_brand_logo", False)),
        brand_id=brand.get("brand_id"),
        text_font_css="'Bahnschrift',sans-serif",
        text_size_px=34,
    )
    if bm_html:
        header_left_parts.append(bm_html)
    if bm_html and org_name:
        header_left_parts.append(f'<span style="width:2px;height:24px;background:{"rgba(255,255,255,0.3)" if is_dark else prof["ink"]};"></span>')
    if org_name:
        header_left_parts.append(f'<span style="font-size:20px;font-weight:800;letter-spacing:0.05em;">{org_name}</span>')

    badge_html = (
        f'<div style="background:{prof["accent"]};color:{"#0B1320" if prof["accent"] in ("#FFB800","#00E5FF","#E5C384","#38BDF8") else "#FFFFFF"};font-size:17px;font-weight:800;padding:8px 18px;border-radius:6px;letter-spacing:0.08em;">{badge}</div>'
        if badge else ""
    )
    if header_left_parts or badge_html:
        header_html = f"""
      <header style="position:relative;z-index:5;display:flex;justify-content:space-between;align-items:center;padding-bottom:20px;border-bottom:2px solid {'rgba(255,255,255,0.16)' if is_dark else prof['ink']};">
        <div style="display:flex;align-items:center;gap:14px;">{"".join(header_left_parts)}</div>
        {badge_html}
      </header>"""
    else:
        header_html = ""

    hazard_top = '<div class="hazard-stripe"></div>' if scenario_id == "07_security_compliance" else ""
    hazard_bot = '<div class="hazard-stripe"></div>' if scenario_id == "07_security_compliance" else ""
    bg_pattern_opt = (state.get("visual_assets") or {}).get("bg_pattern")
    if bg_pattern_opt == "none" or (bg_pattern_opt is None and use_hero_img):
        bg_pattern = ""
    elif bg_pattern_opt == "dots" or scenario_id == "07_security_compliance":
        bg_pattern = '<div class="bg-dot-matrix"></div>'
    else:
        bg_pattern = '<div class="bg-grid-lines"></div>'
    wm_html = f'<div class="bleed-watermark" style="font-size:260px;top:110px;right:-40px;">{prof["wm"]}</div>' if prof["wm"] else ""

    return f"""<!DOCTYPE html>
<html lang="zh-CN">
<head>
  <meta charset="UTF-8">
  <title>{title}</title>
  <style>
{get_local_font_css()}
{BASE_CSS}
.poster-canvas {{
  background: {prof['bg']};
  color: {prof['ink']};
  --grid-color: {prof['grid']};
  --wm-stroke: {prof['wm_stroke']};
}}
.inner-shell {{
  position: relative; z-index: 5; flex: 1;
  padding: 48px 60px 46px;
  display: flex; flex-direction: column; justify-content: flex-start; gap: 26px;
}}
  </style>
</head>
<body>
  <div class="poster-canvas {canvas_cls}">
    {bg_pattern}
    <div class="grain-overlay"></div>
    {wm_html}
    {hero_bg_html}
    {hazard_top}
    <div class="inner-shell">
      {header_html}
      {hero_section}
      {tags_html}
      {meta_html}
      {list_html}
      {footer_html}
    </div>
    {hazard_bot}
  </div>
</body>
</html>
"""


def main():
    parser = argparse.ArgumentParser(description="Render poster_state.json -> Self-Contained HTML")
    parser.add_argument("state_json", type=Path, help="Path to poster_state.json")
    parser.add_argument("output_html", type=Path, help="Output HTML file path")
    args = parser.parse_args()

    state = json.loads(args.state_json.read_text(encoding="utf-8"))
    html_out = render_state_to_html(state)
    args.output_html.parent.mkdir(parents=True, exist_ok=True)
    args.output_html.write_text(html_out, encoding="utf-8")
    print(f"Rendered self-contained HTML -> {args.output_html} ({len(html_out)} chars)")


if __name__ == "__main__":
    main()
