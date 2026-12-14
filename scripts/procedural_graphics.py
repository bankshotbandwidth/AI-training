#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
100% Offline Procedural Visual Engine for `byd-poster-maker-v3`.
Pure Python stdlib + Pillow (zero external pip deps, zero network calls):
  1. Precision Data Visualization (`render_chart_svg`):
     - `donut` : Annular proportion chart with sheen gradients & collision-free legend
     - `bar`   : Horizontal rounded gradient bar comparison chart
     - `kpi`   : Multi-gauge circular progress rings (2-4 KPI metrics)
     - `radar` : Multi-axis capability / scoring radar chart
  2. Procedural Studio Backdrop Renderer (`render_procedural_hero`):
     - `aurora_silk`   : Silky multi-lobe mesh light field + luminous flowing silk ribbons
     - `glass_prism`   : Sunlit architectural translucent frosted glass planes & light beams
     - `ink_wash`      : Modern oriental misty ink-wash mountain layers + sun/moon orb
     - `topo_grid`     : Precision mathematical topographic contour curves + focal grid
     - `festive_bokeh` : Sunlit celebratory depth-of-field bokeh orbs + ribbon arcs
     All styles guarantee clean negative space in the chosen safe zone + micro paper grain.
"""
from __future__ import annotations

import colorsys
import html as html_lib
import math
import random
import time
from pathlib import Path
from typing import Any

from color_extractor import get_mood_palette

ASPECT_DIMS = {
    "9:16": (1080, 1920),
    "3:4": (1080, 1440),
    "16:9": (1920, 1080),
    "1:1": (1080, 1080),
    "2.35:1": (1800, 766),
}

HERO_STYLES = ("aurora_silk", "glass_prism", "ink_wash", "topo_grid", "festive_bokeh")
CHART_TYPES = ("donut", "bar", "kpi", "radar")


# ---------------------------------------------------------------------------
# Color Utilities
# ---------------------------------------------------------------------------

def _hex_to_rgb(hex_str: str, default: tuple[int, int, int] = (22, 93, 255)) -> tuple[int, int, int]:
    s = (hex_str or "").strip().lstrip("#")
    if len(s) == 3:
        s = "".join(c * 2 for c in s)
    if len(s) != 6:
        return default
    try:
        return (int(s[0:2], 16), int(s[2:4], 16), int(s[4:6], 16))
    except ValueError:
        return default


def _rgb_to_hex(rgb: tuple[int, int, int]) -> str:
    return "#{:02X}{:02X}{:02X}".format(
        max(0, min(255, int(rgb[0]))),
        max(0, min(255, int(rgb[1]))),
        max(0, min(255, int(rgb[2]))),
    )


def _mix_rgb(a: tuple[int, int, int], b: tuple[int, int, int], t: float) -> tuple[int, int, int]:
    t = max(0.0, min(1.0, t))
    return (
        int(round(a[0] + (b[0] - a[0]) * t)),
        int(round(a[1] + (b[1] - a[1]) * t)),
        int(round(a[2] + (b[2] - a[2]) * t)),
    )


def _shift_hsl(rgb: tuple[int, int, int], dh: float = 0.0, dl: float = 0.0, ds: float = 0.0) -> tuple[int, int, int]:
    h, l, s = colorsys.rgb_to_hls(rgb[0] / 255.0, rgb[1] / 255.0, rgb[2] / 255.0)
    r, g, b = colorsys.hls_to_rgb(
        (h + dh) % 1.0,
        max(0.04, min(0.96, l + dl)),
        max(0.04, min(0.95, s + ds)),
    )
    return (int(round(r * 255)), int(round(g * 255)), int(round(b * 255)))


def _resolve_palette(
    mood: str | None = None,
    bg: str | None = None,
    accent: str | None = None,
    accent2: str | None = None,
    dark: bool | None = None,
) -> dict[str, Any]:
    pal = None
    if mood:
        pal = get_mood_palette(mood)
        if not pal:
            from color_extractor import list_mood_palettes
            avail = ", ".join(m["id"] for m in list_mood_palettes())
            raise ValueError(f"Unknown mood palette '{mood}'. Available: {avail}")
        pal = dict(pal)
    else:
        pal = dict(get_mood_palette("02_glacier_blue") or {
            "id": "custom",
            "dark": False,
            "bg": "#F2F7FE",
            "surface": "#FFFFFF",
            "ink": "#0D1B35",
            "muted": "#4B6082",
            "accent": "#165DFF",
            "accent2": "#0D47CC",
            "badge_accent": "#2B6EF2",
            "border": "#D2E2FA",
        })
    if bg:
        pal["bg"] = bg
    if accent:
        pal["accent"] = accent
        if not accent2:
            pal["accent2"] = _rgb_to_hex(_shift_hsl(_hex_to_rgb(accent), dh=0.05, dl=-0.06))
            pal["badge_accent"] = _rgb_to_hex(_shift_hsl(_hex_to_rgb(accent), dh=-0.02, dl=0.06, ds=0.08))
    if accent2:
        pal["accent2"] = accent2
    if dark is not None:
        pal["dark"] = bool(dark)
        if dark and not bg:
            pal["bg"] = "#0B1220"
            pal["surface"] = "#131F35"
            pal["ink"] = "#F1F5F9"
            pal["muted"] = "#94A3B8"
            pal["border"] = "#223552"
    return pal


def _build_series_colors(accent_hex: str, count: int, dark: bool = False) -> list[str]:
    """Generate a harmonious editorial multi-series color sequence anchored on accent_hex."""
    base = _hex_to_rgb(accent_hex)
    h0, l0, s0 = colorsys.rgb_to_hls(base[0] / 255.0, base[1] / 255.0, base[2] / 255.0)
    # Golden-angle-inspired curated hue offsets avoiding muddy olive/brown
    offsets = [0.0, 0.085, 0.43, -0.14, 0.24, -0.28, 0.56, 0.16]
    colors: list[str] = []
    for i in range(max(1, count)):
        dh = offsets[i % len(offsets)] + (0.04 * (i // len(offsets)))
        h = (h0 + dh) % 1.0
        # Gently steer muddy yellow-olive hues toward warm amber or crisp teal
        if 0.13 <= h <= 0.23 and not dark:
            h = 0.095 if h < 0.18 else 0.44
        sat = max(0.56, min(0.84, s0 * (1.0 - 0.04 * (i % 3))))
        lit = (0.58 if dark else 0.48) + (0.05 if i % 2 == 1 else 0.0)
        r, g, b = colorsys.hls_to_rgb(h, max(0.32, min(0.70, lit)), sat)
        colors.append(_rgb_to_hex((int(round(r * 255)), int(round(g * 255)), int(round(b * 255)))))
    return colors


def _fmt_num(val: float, unit: str = "") -> str:
    if abs(val - round(val)) < 1e-6:
        num_str = str(int(round(val)))
    else:
        num_str = f"{val:.1f}".rstrip("0").rstrip(".")
    return f"{num_str}{unit}"


def _esc(s: Any) -> str:
    return html_lib.escape(str(s), quote=True)


# ---------------------------------------------------------------------------
# 1. Precision Offline Data Visualization (Vector SVG)
# ---------------------------------------------------------------------------

def _arc_sector_path(cx: float, cy: float, r_out: float, r_in: float, a0: float, a1: float) -> str:
    """SVG path for an annular sector from angle a0 to a1 (radians, 0 = 12 o'clock clockwise)."""
    if a1 - a0 >= math.tau - 1e-4:
        a1 = a0 + math.tau - 0.002
    large = 1 if (a1 - a0) > math.pi else 0
    x0_out = cx + r_out * math.sin(a0)
    y0_out = cy - r_out * math.cos(a0)
    x1_out = cx + r_out * math.sin(a1)
    y1_out = cy - r_out * math.cos(a1)
    x1_in = cx + r_in * math.sin(a1)
    y1_in = cy - r_in * math.cos(a1)
    x0_in = cx + r_in * math.sin(a0)
    y0_in = cy - r_in * math.cos(a0)
    return (
        f"M {x0_out:.2f} {y0_out:.2f} "
        f"A {r_out:.2f} {r_out:.2f} 0 {large} 1 {x1_out:.2f} {y1_out:.2f} "
        f"L {x1_in:.2f} {y1_in:.2f} "
        f"A {r_in:.2f} {r_in:.2f} 0 {large} 0 {x0_in:.2f} {y0_in:.2f} Z"
    )


def render_chart_svg(
    chart_type: str,
    data: list[dict[str, Any]],
    *,
    title: str = "",
    center_value: str = "",
    unit: str = "%",
    mood: str | None = None,
    accent: str | None = None,
    dark: bool | None = None,
    width: int = 920,
    uid_prefix: str = "pc",
) -> str:
    """Render a crisp, collision-free, offline vector SVG data visualization."""
    ctype = chart_type.strip().lower()
    if ctype not in CHART_TYPES:
        raise ValueError(f"Unsupported chart type '{chart_type}'. Choose from: {', '.join(CHART_TYPES)}")
    if not data:
        raise ValueError("Chart data must be a non-empty list of {'label': ..., 'value': ...} items.")

    pal = _resolve_palette(mood=mood, accent=accent, dark=dark)
    is_dark = bool(pal.get("dark", False))
    ink = pal["ink"]
    muted = pal["muted"]
    surface = pal["surface"]
    track_fill = "rgba(255,255,255,0.10)" if is_dark else "rgba(15,23,42,0.065)"
    row_bg = "rgba(255,255,255,0.05)" if is_dark else "rgba(15,23,42,0.032)"
    row_border = "rgba(255,255,255,0.10)" if is_dark else "rgba(15,23,42,0.07)"
    auto_colors = _build_series_colors(pal["accent"], len(data), dark=is_dark)

    items = []
    for idx, raw in enumerate(data):
        lbl = str(raw.get("label", f"项 {idx + 1}")).strip()
        val = float(raw.get("value", 0))
        sub = str(raw.get("sub", "")).strip()
        max_v = float(raw.get("max", 100)) if "max" in raw else None
        col = str(raw.get("color") or auto_colors[idx])
        items.append({"label": lbl, "value": val, "sub": sub, "max": max_v, "color": col})

    if ctype == "donut":
        return _render_donut_svg(items, title, center_value, unit, width, ink, muted, surface, row_bg, row_border, is_dark, uid_prefix)
    if ctype == "bar":
        return _render_bar_svg(items, title, unit, width, ink, muted, track_fill, uid_prefix)
    if ctype == "kpi":
        return _render_kpi_svg(items, unit, width, ink, muted, track_fill, uid_prefix)
    return _render_radar_svg(items, title, unit, width, ink, muted, pal["accent"], is_dark, uid_prefix)


def _render_donut_svg(
    items: list[dict[str, Any]],
    title: str,
    center_value: str,
    unit: str,
    width: int,
    ink: str,
    muted: str,
    surface: str,
    row_bg: str,
    row_border: str,
    is_dark: bool,
    uid: str,
) -> str:
    n = len(items)
    row_h = 56
    row_gap = 12
    legend_h = n * row_h + max(0, n - 1) * row_gap
    height = max(360, legend_h + 44)

    cx = 186.0
    cy = height / 2.0
    r_out = 148.0
    r_in = 82.0
    total = sum(max(0.0, it["value"]) for it in items) or 1.0

    defs = [
        f'<filter id="{uid}_sh" x="-15%" y="-15%" width="130%" height="130%">'
        f'<feDropShadow dx="0" dy="6" stdDeviation="8" flood-color="#0B1320" flood-opacity="{0.30 if is_dark else 0.10}"/>'
        f"</filter>"
    ]
    slices = []
    slice_labels = []
    angle = 0.0
    for idx, it in enumerate(items):
        frac = max(0.0, it["value"]) / total
        sweep = frac * math.tau
        c_rgb = _hex_to_rgb(it["color"])
        c_hi = _rgb_to_hex(_shift_hsl(c_rgb, dl=0.09, ds=0.04))
        c_lo = _rgb_to_hex(_shift_hsl(c_rgb, dl=-0.06, ds=0.02))
        gid = f"{uid}_dg{idx}"
        defs.append(
            f'<linearGradient id="{gid}" x1="0%" y1="0%" x2="100%" y2="100%">'
            f'<stop offset="0%" stop-color="{c_hi}"/><stop offset="100%" stop-color="{c_lo}"/>'
            f"</linearGradient>"
        )
        d = _arc_sector_path(cx, cy, r_out, r_in, angle, angle + sweep)
        slices.append(f'<path d="{d}" fill="url(#{gid})" stroke="{surface}" stroke-width="3" stroke-linejoin="round"/>')
        if frac >= 0.085:
            mid_a = angle + sweep / 2.0
            mr = (r_out + r_in) / 2.0
            lx = cx + mr * math.sin(mid_a)
            ly = cy - mr * math.cos(mid_a)
            pct_txt = _fmt_num(it["value"], unit) if unit == "%" else f"{int(round(frac * 100))}%"
            slice_labels.append(
                f'<text x="{lx:.1f}" y="{ly:.1f}" text-anchor="middle" dominant-baseline="central" '
                f'fill="#FFFFFF" font-family="var(--font-numeric, var(--font-sans))" font-size="22" font-weight="900">{_esc(pct_txt)}</text>'
            )
        angle += sweep

    # Center medallion
    center_parts = [
        f'<circle cx="{cx:.1f}" cy="{cy:.1f}" r="{r_in - 6:.1f}" fill="{surface}"/>',
    ]
    c_title = title or "占比分布"
    if center_value:
        center_parts.append(
            f'<text x="{cx:.1f}" y="{cy - 12:.1f}" text-anchor="middle" dominant-baseline="central" '
            f'fill="{ink}" font-family="var(--font-numeric, var(--font-sans))" font-size="34" font-weight="900">{_esc(center_value)}</text>'
        )
        center_parts.append(
            f'<text x="{cx:.1f}" y="{cy + 22:.1f}" text-anchor="middle" dominant-baseline="central" '
            f'fill="{muted}" font-family="var(--font-sans)" font-size="20" font-weight="700">{_esc(c_title)}</text>'
        )
    else:
        center_parts.append(
            f'<text x="{cx:.1f}" y="{cy:.1f}" text-anchor="middle" dominant-baseline="central" '
            f'fill="{ink}" font-family="var(--font-sans)" font-size="24" font-weight="900">{_esc(c_title)}</text>'
        )

    # Right legend rows
    lx0 = 376
    lw = width - lx0 - 12
    ly0 = (height - legend_h) / 2.0
    legend_parts = []
    for idx, it in enumerate(items):
        ry = ly0 + idx * (row_h + row_gap)
        val_txt = _fmt_num(it["value"], unit)
        val_color = _rgb_to_hex(_shift_hsl(_hex_to_rgb(it["color"]), dl=(0.12 if is_dark else -0.08)))
        legend_parts.append(
            f'<rect x="{lx0}" y="{ry:.1f}" width="{lw}" height="{row_h}" rx="14" fill="{row_bg}" stroke="{row_border}" stroke-width="1.2"/>'
            f'<circle cx="{lx0 + 26}" cy="{ry + row_h / 2:.1f}" r="9" fill="{it["color"]}"/>'
            f'<text x="{lx0 + 48}" y="{ry + row_h / 2:.1f}" dominant-baseline="central" '
            f'fill="{ink}" font-family="var(--font-sans)" font-size="25" font-weight="700">{_esc(it["label"])}</text>'
            f'<text x="{lx0 + lw - 22}" y="{ry + row_h / 2:.1f}" text-anchor="end" dominant-baseline="central" '
            f'fill="{val_color}" font-family="var(--font-numeric, var(--font-sans))" font-size="30" font-weight="900">{_esc(val_txt)}</text>'
        )

    return (
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {width} {height}" '
        f'width="100%" style="display:block;height:auto;overflow:visible;" role="img" aria-label="{_esc(c_title)}">'
        f"<defs>{''.join(defs)}</defs>"
        f'<g filter="url(#{uid}_sh)">{"".join(slices)}</g>'
        f'{"".join(slice_labels)}'
        f'{"".join(center_parts)}'
        f'{"".join(legend_parts)}'
        f"</svg>"
    )


def _render_bar_svg(
    items: list[dict[str, Any]],
    title: str,
    unit: str,
    width: int,
    ink: str,
    muted: str,
    track_fill: str,
    uid: str,
) -> str:
    n = len(items)
    top_pad = 54 if title else 16
    row_h = 84
    height = top_pad + n * row_h + 12
    bar_x = 16
    bar_w = width - 32
    max_val = max((it["max"] or it["value"]) for it in items)
    if unit == "%" and max_val <= 100:
        max_val = 100.0
    max_val = max(1e-6, max_val)

    defs = []
    parts = []
    if title:
        parts.append(
            f'<text x="{bar_x}" y="30" fill="{ink}" font-family="var(--font-sans)" font-size="28" font-weight="900">{_esc(title)}</text>'
        )

    for idx, it in enumerate(items):
        y0 = top_pad + idx * row_h
        c_rgb = _hex_to_rgb(it["color"])
        c_hi = _rgb_to_hex(_shift_hsl(c_rgb, dl=0.10, ds=0.05))
        gid = f"{uid}_bg{idx}"
        defs.append(
            f'<linearGradient id="{gid}" x1="0%" y1="0%" x2="100%" y2="0%">'
            f'<stop offset="0%" stop-color="{it["color"]}"/><stop offset="100%" stop-color="{c_hi}"/>'
            f"</linearGradient>"
        )
        ratio = max(0.0, min(1.0, it["value"] / max_val))
        fill_w = max(24.0, bar_w * ratio)
        val_txt = _fmt_num(it["value"], unit)
        sub_txt = f"  ·  {it['sub']}" if it["sub"] else ""
        parts.append(
            f'<circle cx="{bar_x + 9}" cy="{y0 + 18}" r="7" fill="{it["color"]}"/>'
            f'<text x="{bar_x + 26}" y="{y0 + 19}" dominant-baseline="central" fill="{ink}" '
            f'font-family="var(--font-sans)" font-size="25" font-weight="800">{_esc(it["label"])}'
            f'<tspan fill="{muted}" font-size="21" font-weight="500">{_esc(sub_txt)}</tspan></text>'
            f'<text x="{bar_x + bar_w}" y="{y0 + 19}" text-anchor="end" dominant-baseline="central" '
            f'fill="{it["color"]}" font-family="var(--font-numeric, var(--font-sans))" font-size="30" font-weight="900">{_esc(val_txt)}</text>'
            f'<rect x="{bar_x}" y="{y0 + 42}" width="{bar_w}" height="22" rx="11" fill="{track_fill}"/>'
            f'<rect x="{bar_x}" y="{y0 + 42}" width="{fill_w:.1f}" height="22" rx="11" fill="url(#{gid})"/>'
        )

    return (
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {width} {height}" '
        f'width="100%" style="display:block;height:auto;overflow:visible;" role="img" aria-label="{_esc(title or "数据对比")}">'
        f"<defs>{''.join(defs)}</defs>{''.join(parts)}</svg>"
    )


def _render_kpi_svg(
    items: list[dict[str, Any]],
    unit: str,
    width: int,
    ink: str,
    muted: str,
    track_fill: str,
    uid: str,
) -> str:
    n = min(len(items), 4)
    items = items[:n]
    height = 290
    col_w = width / max(1, n)
    r = 76.0 if n <= 3 else 64.0
    stroke_w = 16.0 if n <= 3 else 14.0
    cy = 108.0
    circ = math.tau * r

    defs = []
    parts = []
    for idx, it in enumerate(items):
        cx = col_w * (idx + 0.5)
        max_v = it["max"] if it["max"] is not None else 100.0
        frac = max(0.02, min(1.0, it["value"] / max(1e-6, max_v)))
        dash = circ * frac
        c_rgb = _hex_to_rgb(it["color"])
        c_hi = _rgb_to_hex(_shift_hsl(c_rgb, dl=0.10, ds=0.05))
        gid = f"{uid}_kg{idx}"
        defs.append(
            f'<linearGradient id="{gid}" x1="0%" y1="0%" x2="100%" y2="100%">'
            f'<stop offset="0%" stop-color="{c_hi}"/><stop offset="100%" stop-color="{it["color"]}"/>'
            f"</linearGradient>"
        )
        val_txt = _fmt_num(it["value"], unit)
        parts.append(
            f'<circle cx="{cx:.1f}" cy="{cy:.1f}" r="{r:.1f}" fill="none" stroke="{track_fill}" stroke-width="{stroke_w:.1f}"/>'
            f'<circle cx="{cx:.1f}" cy="{cy:.1f}" r="{r:.1f}" fill="none" stroke="url(#{gid})" stroke-width="{stroke_w:.1f}" '
            f'stroke-linecap="round" stroke-dasharray="{dash:.2f} {circ:.2f}" transform="rotate(-90 {cx:.1f} {cy:.1f})"/>'
            f'<text x="{cx:.1f}" y="{cy:.1f}" text-anchor="middle" dominant-baseline="central" '
            f'fill="{ink}" font-family="var(--font-numeric, var(--font-sans))" font-size="{40 if n <= 3 else 34}" font-weight="900">{_esc(val_txt)}</text>'
            f'<text x="{cx:.1f}" y="{cy + r + 38:.1f}" text-anchor="middle" dominant-baseline="central" '
            f'fill="{ink}" font-family="var(--font-sans)" font-size="25" font-weight="800">{_esc(it["label"])}</text>'
        )
        if it["sub"]:
            parts.append(
                f'<text x="{cx:.1f}" y="{cy + r + 70:.1f}" text-anchor="middle" dominant-baseline="central" '
                f'fill="{muted}" font-family="var(--font-sans)" font-size="20" font-weight="500">{_esc(it["sub"])}</text>'
            )

    return (
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {width} {height}" '
        f'width="100%" style="display:block;height:auto;overflow:visible;" role="img" aria-label="核心指标达成">'
        f"<defs>{''.join(defs)}</defs>{''.join(parts)}</svg>"
    )


def _render_radar_svg(
    items: list[dict[str, Any]],
    title: str,
    unit: str,
    width: int,
    ink: str,
    muted: str,
    accent: str,
    is_dark: bool,
    uid: str,
) -> str:
    n = len(items)
    if n < 3:
        raise ValueError("Radar chart requires at least 3 dimensions.")
    height = 504 if title else 460
    cx = width / 2.0
    cy = 278.0 if title else 235.0
    r_max = 148.0
    max_v = max((it["max"] or it["value"]) for it in items)
    if unit == "%" and max_v <= 100:
        max_v = 100.0
    max_v = max(1e-6, max_v)

    grid_stroke = "rgba(255,255,255,0.16)" if is_dark else "rgba(15,23,42,0.12)"
    parts = []
    if title:
        parts.append(
            f'<text x="{cx:.1f}" y="30" text-anchor="middle" fill="{ink}" font-family="var(--font-sans)" font-size="28" font-weight="900">{_esc(title)}</text>'
        )

    # Concentric grid polygons
    for lvl in (0.25, 0.5, 0.75, 1.0):
        pts = []
        for i in range(n):
            a = math.tau * i / n
            pts.append(f"{cx + r_max * lvl * math.sin(a):.1f},{cy - r_max * lvl * math.cos(a):.1f}")
        parts.append(f'<polygon points="{" ".join(pts)}" fill="none" stroke="{grid_stroke}" stroke-width="1.4"/>')

    # Spokes & outer labels
    data_pts = []
    dots = []
    for i, it in enumerate(items):
        a = math.tau * i / n
        sa, ca = math.sin(a), math.cos(a)
        ox = cx + r_max * sa
        oy = cy - r_max * ca
        parts.append(f'<line x1="{cx:.1f}" y1="{cy:.1f}" x2="{ox:.1f}" y2="{oy:.1f}" stroke="{grid_stroke}" stroke-width="1.2"/>')

        frac = max(0.08, min(1.0, it["value"] / max_v))
        dx = cx + r_max * frac * sa
        dy = cy - r_max * frac * ca
        data_pts.append(f"{dx:.1f},{dy:.1f}")
        dots.append(f'<circle cx="{dx:.1f}" cy="{dy:.1f}" r="6.5" fill="{accent}" stroke="#FFFFFF" stroke-width="2.5"/>')

        lr = r_max + 30.0
        lx = cx + lr * sa
        ly = cy - lr * ca
        if abs(sa) < 0.22:
            anchor = "middle"
            ly += -10 if ca > 0 else 14
        elif sa > 0:
            anchor = "start"
            lx += 6
        else:
            anchor = "end"
            lx -= 6
        val_txt = _fmt_num(it["value"], unit)
        parts.append(
            f'<text x="{lx:.1f}" y="{ly:.1f}" text-anchor="{anchor}" dominant-baseline="central" '
            f'fill="{ink}" font-family="var(--font-sans)" font-size="24" font-weight="800">{_esc(it["label"])} '
            f'<tspan fill="{accent}" font-family="var(--font-numeric, var(--font-sans))" font-size="24" font-weight="900">{_esc(val_txt)}</tspan></text>'
        )

    c_rgb = _hex_to_rgb(accent)
    c_hi = _rgb_to_hex(_shift_hsl(c_rgb, dh=0.06, dl=0.10))
    defs = (
        f'<linearGradient id="{uid}_rf" x1="0%" y1="0%" x2="100%" y2="100%">'
        f'<stop offset="0%" stop-color="{c_hi}" stop-opacity="0.38"/>'
        f'<stop offset="100%" stop-color="{accent}" stop-opacity="0.18"/>'
        f"</linearGradient>"
    )
    parts.append(f'<polygon points="{" ".join(data_pts)}" fill="url(#{uid}_rf)" stroke="{accent}" stroke-width="3.5" stroke-linejoin="round"/>')
    parts.extend(dots)

    return (
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {width} {height}" '
        f'width="100%" style="display:block;height:auto;overflow:visible;" role="img" aria-label="{_esc(title or "多维能力评估")}">'
        f"<defs>{defs}</defs>{''.join(parts)}</svg>"
    )


# ---------------------------------------------------------------------------
# 2. Procedural High-Craft Studio Backdrop Renderer (Pure Pillow, <250ms)
# ---------------------------------------------------------------------------

def _render_mesh_base(
    w: int,
    h: int,
    bg_rgb: tuple[int, int, int],
    lobes: list[tuple[float, float, float, tuple[int, int, int], float]],
):
    """
    Fast multi-lobe organic Gaussian light field rendered on a compact grid
    and BICUBIC-upscaled for silky zero-banding gradients (~45ms).
    Each lobe: (nx, ny, radius_norm, rgb, strength).
    """
    from PIL import Image

    gw = 160
    gh = max(68, int(round(gw * h / max(1, w))))
    aspect = w / max(1, h)
    br, bg_g, bb = float(bg_rgb[0]), float(bg_rgb[1]), float(bg_rgb[2])

    # Precompute 1D coordinate arrays
    xs = [(x + 0.5) / gw for x in range(gw)]
    ys = [(y + 0.5) / gh for y in range(gh)]

    # Precompute per-lobe x & y Gaussian terms (separable! O(gw+gh) instead of O(gw*gh) exp calls!)
    lobe_terms = []
    for lx, ly, rad, lrgb, strength in lobes:
        inv2r2 = 1.0 / max(1e-4, 2.0 * rad * rad)
        ex = [math.exp(-(((x - lx) * aspect) ** 2) * inv2r2) for x in xs]
        ey = [math.exp(-((y - ly) ** 2) * inv2r2) for y in ys]
        lobe_terms.append((ex, ey, lrgb[0] - br, lrgb[1] - bg_g, lrgb[2] - bb, strength))

    buf = bytearray(gw * gh * 3)
    idx = 0
    for yi in range(gh):
        # Gather row weights per lobe
        row_lobes = [(ex, ey[yi] * st, dr, dg, db) for (ex, ey, dr, dg, db, st) in lobe_terms]
        for xi in range(gw):
            r = br
            g = bg_g
            b = bb
            for ex, wy, dr, dg, db in row_lobes:
                wt = ex[xi] * wy
                if wt > 0.002:
                    r += dr * wt
                    g += dg * wt
                    b += db * wt
            buf[idx] = 0 if r < 0 else (255 if r > 255 else int(r))
            buf[idx + 1] = 0 if g < 0 else (255 if g > 255 else int(g))
            buf[idx + 2] = 0 if b < 0 else (255 if b > 255 else int(b))
            idx += 3

    small = Image.frombytes("RGB", (gw, gh), bytes(buf))
    return small.resize((w, h), Image.Resampling.BICUBIC)


def _apply_safe_zone_scrim(canvas, bg_rgb: tuple[int, int, int], safe_zone: str):
    """Smoothly feather the safe typography zone into bg_rgb for effortless WCAG AA readability."""
    from PIL import Image

    w, h = canvas.size
    if safe_zone == "none":
        return canvas

    # Build a 1D alpha ramp and resize to WxH (microsecond cost, zero banding)
    if safe_zone in ("bottom", "top"):
        ramp_len = 256
        alpha_vals = bytearray(ramp_len)
        for i in range(ramp_len):
            t = i / (ramp_len - 1)
            if safe_zone == "bottom":
                # 0% scrim at top 0..34%, smooth cubic rise to 88% opacity at 78..100%
                u = max(0.0, min(1.0, (t - 0.34) / 0.44))
            else:
                u = max(0.0, min(1.0, (0.66 - t) / 0.44))
            u_smooth = u * u * (3.0 - 2.0 * u)
            alpha_vals[i] = int(round(224 * u_smooth))
        mask = Image.frombytes("L", (1, ramp_len), bytes(alpha_vals)).resize((w, h), Image.Resampling.BILINEAR)
    elif safe_zone in ("left", "right"):
        ramp_len = 256
        alpha_vals = bytearray(ramp_len)
        for i in range(ramp_len):
            t = i / (ramp_len - 1)
            if safe_zone == "left":
                u = max(0.0, min(1.0, (0.62 - t) / 0.36))
            else:
                u = max(0.0, min(1.0, (t - 0.38) / 0.36))
            u_smooth = u * u * (3.0 - 2.0 * u)
            alpha_vals[i] = int(round(226 * u_smooth))
        mask = Image.frombytes("L", (ramp_len, 1), bytes(alpha_vals)).resize((w, h), Image.Resampling.BILINEAR)
    else:
        return canvas

    solid = Image.new("RGB", (w, h), bg_rgb)
    return Image.composite(solid, canvas, mask)


def _apply_paper_grain(canvas, seed: int, dark: bool):
    """Overlay a fine deterministic tactile paper/film grain tile (< 18ms) to eliminate digital banding."""
    from PIL import Image

    w, h = canvas.size
    rng = random.Random(seed + 7919)
    ts = 128
    # Subtle +/- grain around neutral 128
    amp = 10 if dark else 8
    raw = bytes(128 + rng.randint(-amp, amp) for _ in range(ts * ts))
    tile = Image.frombytes("L", (ts, ts), raw)
    # Build tiled noise quickly
    grain_rgb = Image.new("RGB", (w, h))
    tile_rgb = Image.merge("RGB", (tile, tile, tile))
    for yy in range(0, h, ts):
        for xx in range(0, w, ts):
            grain_rgb.paste(tile_rgb, (xx, yy))
    return Image.blend(canvas, grain_rgb, 0.032 if not dark else 0.045)


def _draw_aurora_silk(canvas, pal: dict[str, Any], seed: int, landscape: bool):
    """Layered luminous silk light ribbons (half-res ambient blur for creamy 5x speed)."""
    from PIL import Image, ImageDraw, ImageFilter

    w, h = canvas.size
    hw, hh = max(160, w // 2), max(160, h // 2)
    is_dark = bool(pal["dark"])
    acc = _hex_to_rgb(pal["accent"])
    acc2 = _hex_to_rgb(pal.get("accent2", pal["accent"]))
    badge = _hex_to_rgb(pal.get("badge_accent", pal["accent"]))
    white = (255, 255, 255)
    c_main = _mix_rgb(acc, white, 0.52) if not is_dark else _mix_rgb(acc, _hex_to_rgb(pal["bg"]), 0.45)
    c_sec = _mix_rgb(badge, white, 0.58) if not is_dark else _mix_rgb(badge, _hex_to_rgb(pal["bg"]), 0.50)
    c_hi = white if not is_dark else _mix_rgb(badge, white, 0.42)
    rng = random.Random(seed)

    # Layer 1: Wide glowing silk bands at half-res (init transparent with band hue -> ZERO dark blur halos!)
    out = canvas.convert("RGBA")
    steps = 44
    ribbon_specs = [
        (0.16 if not landscape else 0.24, 0.11, c_main, 0.44 if not is_dark else 0.46, hh * 0.16),
        (0.28 if not landscape else 0.50, 0.09, c_sec, 0.36 if not is_dark else 0.38, hh * 0.13),
        (0.08 if not landscape else 0.72, 0.07, _mix_rgb(acc2, white, 0.65) if not is_dark else acc2, 0.28, hh * 0.10),
    ]
    for idx, (y_base, amp, col, alpha_f, thickness) in enumerate(ribbon_specs):
        glow = Image.new("RGBA", (hw, hh), (col[0], col[1], col[2], 0))
        gd = ImageDraw.Draw(glow)
        phase = rng.uniform(0.0, math.tau) + idx * 1.45
        freq = rng.uniform(1.1, 1.45)
        top_pts = []
        bot_pts = []
        for s in range(steps + 1):
            t = s / steps
            x = (-30 + t * (hw + 60)) if not landscape else (hw * 0.34 + t * (hw * 0.72))
            wave = math.sin(t * math.pi * freq + phase) * (hh * amp)
            drift = (t - 0.5) * (hh * 0.14) * (-1 if idx % 2 == 0 else 1)
            yc = hh * y_base + wave + drift
            th = thickness * (0.55 + 0.65 * math.sin(t * math.pi))
            top_pts.append((x, yc - th * 0.5))
            bot_pts.append((x, yc + th * 0.5))
        gd.polygon(top_pts + list(reversed(bot_pts)), fill=(col[0], col[1], col[2], int(255 * alpha_f)))
        glow = glow.filter(ImageFilter.GaussianBlur(radius=max(18, hw // 24))).resize((w, h), Image.Resampling.BICUBIC)
        out = Image.alpha_composite(out, glow)

    # Layer 2: Soft luminous parallel silk-fold specular caustics (graceful sweeping curves, no X-crossing)
    sheen = Image.new("RGBA", (hw, hh), (c_hi[0], c_hi[1], c_hi[2], 0))
    sd = ImageDraw.Draw(sheen)
    base_phase = rng.uniform(0.2, 1.8)
    for idx in range(2):
        phase = base_phase + idx * 0.45
        y_base = (0.14 + idx * 0.11) if not landscape else (0.30 + idx * 0.24)
        top_pts = []
        bot_pts = []
        for s in range(steps + 1):
            t = s / steps
            x = (-20 + t * (hw + 40)) if not landscape else (hw * 0.38 + t * (hw * 0.68))
            yc = hh * y_base + math.sin(t * math.pi * 1.15 + phase) * (hh * 0.065) - (t - 0.5) * (hh * 0.12)
            th = (hh * (0.024 - idx * 0.006)) * (0.25 + 0.95 * math.sin(t * math.pi))
            top_pts.append((x, yc - th))
            bot_pts.append((x, yc + th))
        sd.polygon(top_pts + list(reversed(bot_pts)), fill=(c_hi[0], c_hi[1], c_hi[2], (145 - idx * 35) if not is_dark else (80 - idx * 20)))
    sheen = sheen.filter(ImageFilter.GaussianBlur(radius=11)).resize((w, h), Image.Resampling.BICUBIC)
    return Image.alpha_composite(out, sheen).convert("RGB")


def _draw_glass_prism(canvas, pal: dict[str, Any], seed: int, landscape: bool):
    """Editorial architectural sunlight beams + translucent frosted glass planes (focused away from headline)."""
    from PIL import Image, ImageDraw, ImageFilter

    w, h = canvas.size
    hw, hh = max(160, w // 2), max(160, h // 2)
    is_dark = bool(pal["dark"])
    acc = _hex_to_rgb(pal["accent"])
    badge = _hex_to_rgb(pal.get("badge_accent", pal["accent"]))
    white = (255, 255, 255)
    rng = random.Random(seed)

    # Soft diagonal sunlight beams at half-res (same-color transparent init -> zero gray edges!)
    beam_col = white if not is_dark else _mix_rgb(badge, white, 0.35)
    beams = Image.new("RGBA", (hw, hh), (beam_col[0], beam_col[1], beam_col[2], 0))
    bd = ImageDraw.Draw(beams)
    for i in range(3):
        ox = hw * (0.62 + i * 0.16)
        bw = hw * rng.uniform(0.12, 0.19)
        poly = [(ox, -20), (ox + bw, -20), (ox - hw * 0.36 + bw, hh * 0.65), (ox - hw * 0.36, hh * 0.65)]
        bd.polygon(poly, fill=(beam_col[0], beam_col[1], beam_col[2], 82 if not is_dark else 42))
    beams = beams.filter(ImageFilter.GaussianBlur(radius=24)).resize((w, h), Image.Resampling.BICUBIC)
    out = Image.alpha_composite(canvas.convert("RGBA"), beams)

    # Frosted architectural glass shards clustered toward upper-right & mid-right
    sh_rgb = (15, 25, 45)
    sh_half = Image.new("RGBA", (hw, hh), (sh_rgb[0], sh_rgb[1], sh_rgb[2], 0))
    sh_draw = ImageDraw.Draw(sh_half)
    planes = [
        (0.80, 0.14, 0.36, 0.24, -18, acc, 0.18 if not is_dark else 0.16),
        (0.92, 0.28, 0.28, 0.20, 14, badge, 0.15 if not is_dark else 0.14),
        (0.64, 0.31 if not landscape else 0.74, 0.22, 0.14, -26, white if not is_dark else acc, 0.26 if not is_dark else 0.12),
    ]
    polys_full = []
    for px_n, py_n, pw_n, ph_n, deg, col, a_f in planes:
        cx, cy = w * px_n, h * py_n
        pw, ph = w * pw_n, (h if not landscape else w) * ph_n * 0.68
        rad = math.radians(deg)
        ca, sa = math.cos(rad), math.sin(rad)
        corners = [(-pw / 2, -ph / 2), (pw / 2, -ph / 2), (pw / 2, ph / 2), (-pw / 2, ph / 2)]
        rpts = [(cx + x * ca - y * sa, cy + x * sa + y * ca) for (x, y) in corners]
        polys_full.append((rpts, col, a_f))
        spts_h = [((x + 10) * 0.5, (y + 18) * 0.5) for (x, y) in rpts]
        sh_draw.polygon(spts_h, fill=(15, 25, 45, 20 if not is_dark else 58))

    sh_full = sh_half.filter(ImageFilter.GaussianBlur(radius=14)).resize((w, h), Image.Resampling.BICUBIC)
    out = Image.alpha_composite(out, sh_full)

    pl = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    pd = ImageDraw.Draw(pl)
    for rpts, col, a_f in polys_full:
        fill_rgb = _mix_rgb(col, white, 0.66) if not is_dark else _mix_rgb(col, white, 0.16)
        pd.polygon(rpts, fill=(fill_rgb[0], fill_rgb[1], fill_rgb[2], int(255 * a_f)))
        pd.line(rpts + [rpts[0]], fill=(255, 255, 255, 160 if not is_dark else 75), width=2)
    return Image.alpha_composite(out, pl).convert("RGB")


def _draw_ink_wash(canvas, pal: dict[str, Any], seed: int, landscape: bool):
    """Modern oriental misty ink-wash mountain layers (zero horizontal seams) + warm sun/moon orb."""
    from PIL import Image, ImageDraw, ImageFilter

    w, h = canvas.size
    hw, hh = max(160, w // 2), max(160, h // 2)
    is_dark = bool(pal["dark"])
    acc = _hex_to_rgb(pal["accent"])
    ink = _hex_to_rgb(pal["ink"])
    bg = _hex_to_rgb(pal["bg"])
    badge = _hex_to_rgb(pal.get("badge_accent", pal["accent"]))
    rng = random.Random(seed)

    # Render orb + distant misty mountains at half-res (fast creamy atmospheric haze)
    scene = Image.new("RGBA", (hw, hh), (0, 0, 0, 0))

    # Warm translucent sun / moon orb in upper-right focal corner (same-color transparent init -> zero dark ring!)
    orb_col = _mix_rgb(badge, (245, 206, 158), 0.58) if not is_dark else _mix_rgb(badge, (255, 232, 195), 0.40)
    orb = Image.new("RGBA", (hw, hh), (orb_col[0], orb_col[1], orb_col[2], 0))
    od = ImageDraw.Draw(orb)
    ox = int(hw * (0.78 if not landscape else 0.80))
    oy = int(hh * (0.14 if not landscape else 0.28))
    orad = int(min(hw, hh) * 0.115)
    od.ellipse((ox - orad, oy - orad, ox + orad, oy + orad), fill=(orb_col[0], orb_col[1], orb_col[2], 130 if not is_dark else 145))
    scene = Image.alpha_composite(scene, orb.filter(ImageFilter.GaussianBlur(radius=16)))
    scene = Image.alpha_composite(scene, orb.filter(ImageFilter.GaussianBlur(radius=2.0)))

    # 4 layered misty mountain ranges extending all the way to bottom (hh) so safe_zone scrim fades them seamlessly!
    base_y_ratios = [0.24, 0.30, 0.36, 0.43] if not landscape else [0.46, 0.56, 0.66, 0.76]
    blurs = [10, 6, 3, 1.0]
    alphas = [34, 48, 64, 82] if not is_dark else [44, 62, 82, 102]
    for idx, (yr, blur_r, al) in enumerate(zip(base_y_ratios, blurs, alphas)):
        m_col = _mix_rgb(acc, ink, 0.22 + idx * 0.10) if not is_dark else _mix_rgb(acc, bg, 0.52 - idx * 0.07)
        layer = Image.new("RGBA", (hw, hh), (m_col[0], m_col[1], m_col[2], 0))
        ld = ImageDraw.Draw(layer)
        p1 = rng.uniform(0.0, math.tau)
        p2 = rng.uniform(0.0, math.tau)
        pts = []
        steps = 64
        for s in range(steps + 1):
            t = s / steps
            x = t * hw
            ridge = (
                math.sin(t * math.pi * (1.5 + idx * 0.42) + p1) * (hh * (0.048 - idx * 0.006))
                + math.sin(t * math.pi * (3.6 + idx * 0.65) + p2) * (hh * 0.017)
                + math.cos(t * math.pi * 6.2 + idx) * (hh * 0.005)
            )
            pts.append((x, hh * yr + ridge))
        poly = pts + [(hw, hh + 10), (0, hh + 10)]
        ld.polygon(poly, fill=(m_col[0], m_col[1], m_col[2], al))
        if blur_r > 0:
            layer = layer.filter(ImageFilter.GaussianBlur(radius=blur_r))
        scene = Image.alpha_composite(scene, layer)

    out = Image.alpha_composite(canvas.convert("RGBA"), scene.resize((w, h), Image.Resampling.BICUBIC))
    return out.convert("RGB")


def _draw_topo_grid(canvas, pal: dict[str, Any], seed: int, landscape: bool):
    """Precision Swiss/tech topographic contour rings + subtle focal dot grid."""
    from PIL import Image, ImageDraw

    w, h = canvas.size
    is_dark = bool(pal["dark"])
    acc = _hex_to_rgb(pal["accent"])
    badge = _hex_to_rgb(pal.get("badge_accent", pal["accent"]))
    rng = random.Random(seed)

    layer = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    ld = ImageDraw.Draw(layer)

    # Subtle dot matrix concentrated toward upper-right focal zone
    step = 44
    dot_a = 38 if not is_dark else 48
    for yy in range(28, int(h * (0.56 if not landscape else 0.96)), step):
        for xx in range(int(w * (0.12 if not landscape else 0.44)), w - 20, step):
            fx = (xx / w - 0.82)
            fy = (yy / h - (0.18 if not landscape else 0.46))
            dist = math.hypot(fx, fy)
            if dist < 0.68:
                a = int(dot_a * max(0.0, 1.0 - dist / 0.68))
                if a > 4:
                    ld.ellipse((xx - 2, yy - 2, xx + 2, yy + 2), fill=(acc[0], acc[1], acc[2], a))

    # Concentric organically perturbed topographic contour curves centered upper-right
    cx = w * (0.82 if not landscape else 0.82)
    cy = h * (0.16 if not landscape else 0.46)
    p1 = rng.uniform(0.0, math.tau)
    p2 = rng.uniform(0.0, math.tau)
    for ring in range(1, 13):
        base_r = ring * min(w, h) * 0.052
        pts = []
        for k in range(96):
            th = math.tau * k / 95.0
            wobble = 1.0 + 0.14 * math.sin(th * 3.0 + p1 + ring * 0.18) + 0.07 * math.cos(th * 5.0 + p2)
            rx = cx + base_r * wobble * math.cos(th) * 1.15
            ry = cy + base_r * wobble * math.sin(th) * 0.88
            pts.append((rx, ry))
        alpha = max(16, int((95 if not is_dark else 110) * (1.0 - ring / 15.0)))
        col = acc if ring % 3 != 0 else badge
        ld.line(pts, fill=(col[0], col[1], col[2], alpha), width=2 if ring % 3 == 0 else 1)

    # Highlighted technical nodes on select contours
    for ring in (3, 6, 9):
        th = rng.uniform(1.1, 2.7)
        br = ring * min(w, h) * 0.052
        wob = 1.0 + 0.14 * math.sin(th * 3.0 + p1 + ring * 0.18) + 0.07 * math.cos(th * 5.0 + p2)
        nx = cx + br * wob * math.cos(th) * 1.15
        ny = cy + br * wob * math.sin(th) * 0.88
        ld.ellipse((nx - 6, ny - 6, nx + 6, ny + 6), fill=(badge[0], badge[1], badge[2], 185))
        ld.ellipse((nx - 14, ny - 14, nx + 14, ny + 14), outline=(badge[0], badge[1], badge[2], 85), width=2)

    return Image.alpha_composite(canvas.convert("RGBA"), layer).convert("RGB")


def _draw_festive_bokeh(canvas, pal: dict[str, Any], seed: int, landscape: bool):
    """Cheerful sunlit depth-of-field bokeh orbs (half-res ambient blur for creamy 5x speed)."""
    from PIL import Image, ImageDraw, ImageFilter

    w, h = canvas.size
    hw, hh = max(160, w // 2), max(160, h // 2)
    is_dark = bool(pal["dark"])
    acc = _hex_to_rgb(pal["accent"])
    badge = _hex_to_rgb(pal.get("badge_accent", pal["accent"]))
    warm = _shift_hsl(badge, dh=0.06, dl=0.14, ds=0.06)
    white = (255, 255, 255)
    rng = random.Random(seed)

    # Background dreamy blurred bokeh orbs grouped by hue (same-color transparent init -> pure optical bokeh!)
    out = canvas.convert("RGBA")
    palette_orbs = [
        _mix_rgb(badge, white, 0.35) if not is_dark else badge,
        _mix_rgb(warm, white, 0.38) if not is_dark else warm,
        white if not is_dark else acc,
    ]
    for col in palette_orbs:
        far = Image.new("RGBA", (hw, hh), (col[0], col[1], col[2], 0))
        fd = ImageDraw.Draw(far)
        for _ in range(5):
            ox = rng.uniform(0.10, 0.96) * hw if not landscape else rng.uniform(0.42, 0.96) * hw
            oy = rng.uniform(0.02, 0.42) * hh if not landscape else rng.uniform(0.06, 0.92) * hh
            rad = rng.uniform(0.045, 0.13) * min(hw, hh)
            a = rng.randint(52, 108) if not is_dark else rng.randint(36, 72)
            fd.ellipse((ox - rad, oy - rad, ox + rad, oy + rad), fill=(col[0], col[1], col[2], a))
        far = far.filter(ImageFilter.GaussianBlur(radius=14)).resize((w, h), Image.Resampling.BICUBIC)
        out = Image.alpha_composite(out, far)

    # Mid-ground crisp translucent bokeh rings
    mid = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    md = ImageDraw.Draw(mid)
    for _ in range(9):
        ox = rng.uniform(0.10, 0.94) * w if not landscape else rng.uniform(0.48, 0.94) * w
        oy = rng.uniform(0.03, 0.34) * h if not landscape else rng.uniform(0.08, 0.90) * h
        rad = rng.uniform(0.015, 0.045) * min(w, h)
        col = rng.choice(palette_orbs)
        md.ellipse((ox - rad, oy - rad, ox + rad, oy + rad), fill=(col[0], col[1], col[2], 64), outline=(255, 255, 255, 135), width=2)
    return Image.alpha_composite(out, mid).convert("RGB")


def render_procedural_hero(
    output: str | Path,
    *,
    style: str = "aurora_silk",
    mood: str | None = None,
    aspect: str = "9:16",
    safe_zone: str | None = None,
    accent: str | None = None,
    bg: str | None = None,
    dark: bool | None = None,
    seed: int = 42,
) -> dict[str, Any]:
    """
    Generate an offline, studio-grade, zero-banding procedural hero backdrop PNG/JPG.
    Calibrated for high WCAG typography contrast in both light (airy pastel) and dark (deep velvet) modes.
    """
    t0 = time.perf_counter()
    st = style.strip().lower()
    if st not in HERO_STYLES:
        raise ValueError(f"Unsupported procedural hero style '{style}'. Choose from: {', '.join(HERO_STYLES)}")

    if aspect in ASPECT_DIMS:
        w, h = ASPECT_DIMS[aspect]
    elif "x" in aspect.lower():
        parts = aspect.lower().split("x", 1)
        w, h = max(320, int(parts[0])), max(320, int(parts[1]))
    else:
        raise ValueError(f"Unsupported aspect '{aspect}'. Use one of {list(ASPECT_DIMS.keys())} or WxH.")

    landscape = w > h
    zone = safe_zone or ("left" if landscape else "bottom")
    pal = _resolve_palette(mood=mood, bg=bg, accent=accent, dark=dark)
    is_dark = bool(pal["dark"])
    bg_rgb = _hex_to_rgb(pal["bg"])
    acc_rgb = _hex_to_rgb(pal["accent"])
    acc2_rgb = _hex_to_rgb(pal.get("accent2", pal["accent"]))
    badge_rgb = _hex_to_rgb(pal.get("badge_accent", pal["accent"]))

    # Calibrated editorial luminance:
    # - Light themes stay luminous pastel (L >= 0.80) so dark headlines achieve >10:1 WCAG contrast
    # - Dark themes stay deep atmospheric velvet (L <= 0.24) so white headlines achieve >11:1 contrast
    if is_dark:
        c1 = _mix_rgb(acc_rgb, bg_rgb, 0.66)
        c2 = _mix_rgb(badge_rgb, bg_rgb, 0.72)
        c3 = _mix_rgb(_shift_hsl(acc2_rgb, dh=0.09, dl=0.04), bg_rgb, 0.76)
        s1, s2, s3 = 0.72, 0.56, 0.48
    else:
        c1 = _mix_rgb(badge_rgb, (255, 255, 255), 0.72)
        c2 = _mix_rgb(_shift_hsl(acc_rgb, dh=0.07, dl=0.14), (255, 255, 255), 0.78)
        c3 = _mix_rgb(_shift_hsl(acc2_rgb, dh=-0.08, dl=0.16), (255, 255, 255), 0.84)
        s1, s2, s3 = 0.84, 0.66, 0.56

    if landscape:
        lobes = [
            (0.86, 0.24, 0.44, c1, s1),
            (0.72, 0.74, 0.42, c2, s2),
            (0.94, 0.80, 0.36, c3, s3),
            (0.28, 0.14, 0.38, c3, 0.25),
        ]
    else:
        lobes = [
            (0.88, 0.12, 0.46, c1, s1),
            (0.16, 0.18, 0.40, c3, s3 * 0.72),
            (0.64, 0.32, 0.44, c2, s2),
            (0.90, 0.46, 0.38, c3, 0.38),
        ]

    canvas = _render_mesh_base(w, h, bg_rgb, lobes)

    if st == "aurora_silk":
        canvas = _draw_aurora_silk(canvas, pal, seed, landscape)
    elif st == "glass_prism":
        canvas = _draw_glass_prism(canvas, pal, seed, landscape)
    elif st == "ink_wash":
        canvas = _draw_ink_wash(canvas, pal, seed, landscape)
    elif st == "topo_grid":
        canvas = _draw_topo_grid(canvas, pal, seed, landscape)
    elif st == "festive_bokeh":
        canvas = _draw_festive_bokeh(canvas, pal, seed, landscape)

    canvas = _apply_safe_zone_scrim(canvas, bg_rgb, zone)
    canvas = _apply_paper_grain(canvas, seed, is_dark)

    dst = Path(output).resolve()
    dst.parent.mkdir(parents=True, exist_ok=True)
    if dst.suffix.lower() in (".jpg", ".jpeg"):
        canvas.save(dst, format="JPEG", quality=92, optimize=True)
    else:
        canvas.save(dst, format="PNG", compress_level=3)

    return {
        "output": str(dst),
        "uri": dst.as_uri(),
        "style": st,
        "mood": pal.get("id", "custom"),
        "aspect": aspect,
        "safe_zone": zone,
        "width": w,
        "height": h,
        "bytes": dst.stat().st_size,
        "elapsedMs": int((time.perf_counter() - t0) * 1000),
    }
