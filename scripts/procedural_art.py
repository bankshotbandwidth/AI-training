#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Module 3: Precision Offline Vector Data Charts & Tactile Haptic Texture Engine (`procedural_art.py`).
- Zero-hallucination pure-Python SVG data visualizations (`donut`, `bar`, `kpi`, `radar`).
- Kenya Hara Haptic tactile paper grain overlay CSS (`multiply` on light paper, `screen` on dark velvet).
"""
from __future__ import annotations

import colorsys
import html as html_lib
import math
from typing import Any

from media_pipeline import get_mood_palette, hex_to_rgb, rgb_to_hex

CHART_TYPES = ("donut", "bar", "kpi", "radar")


def get_tactile_grain_css() -> str:
    """Universal subtle paper/film micro-grain eliminating digital plastic glare."""
    return (
        ".grain-overlay {\n"
        "  position: absolute; inset: 0; pointer-events: none; z-index: 60;\n"
        "  opacity: 0.035; mix-blend-mode: multiply;\n"
        '  background-image: url("data:image/svg+xml,%3Csvg viewBox=\'0 0 240 240\' xmlns=\'http://www.w3.org/2000/svg\'%3E%3Cfilter id=\'n\'%3E%3CfeTurbulence type=\'fractalNoise\' baseFrequency=\'0.85\' numOctaves=\'3\' stitchTiles=\'stitch\'/%3E%3C/filter%3E%3Crect width=\'100%25\' height=\'100%25\' filter=\'url(%23n)\'/%3E%3C/svg%3E");\n'
        "}\n"
        ".grain-overlay.dark { mix-blend-mode: screen; opacity: 0.042; }\n"
    )


def _esc(val: Any) -> str:
    return html_lib.escape(str(val), quote=True)


def _fmt_num(val: float, unit: str = "") -> str:
    if abs(val - round(val)) < 1e-6:
        s = str(int(round(val)))
    else:
        s = f"{val:.1f}".rstrip("0").rstrip(".")
    return f"{s}{unit}"


def _series_colors(accent_hex: str, count: int, dark: bool) -> list[str]:
    base = hex_to_rgb(accent_hex)
    h0, _, s0 = colorsys.rgb_to_hls(base[0] / 255.0, base[1] / 255.0, base[2] / 255.0)
    offsets = [0.0, 0.085, 0.43, -0.14, 0.24, -0.28]
    out = []
    for i in range(max(1, count)):
        h = (h0 + offsets[i % len(offsets)]) % 1.0
        if 0.13 <= h <= 0.23 and not dark:
            h = 0.095 if h < 0.18 else 0.44
        sat = max(0.56, min(0.84, s0 if s0 > 0.2 else 0.65))
        lit = (0.60 if dark else 0.47) + (0.04 if i % 2 else 0.0)
        r, g, b = colorsys.hls_to_rgb(h, lit, sat)
        out.append(rgb_to_hex((int(round(r * 255)), int(round(g * 255)), int(round(b * 255)))))
    return out


def _arc_path(cx: float, cy: float, r_out: float, r_in: float, a0: float, a1: float) -> str:
    if a1 - a0 >= math.tau - 1e-4:
        a1 = a0 + math.tau - 0.002
    large = 1 if (a1 - a0) > math.pi else 0
    x0o, y0o = cx + r_out * math.sin(a0), cy - r_out * math.cos(a0)
    x1o, y1o = cx + r_out * math.sin(a1), cy - r_out * math.cos(a1)
    x1i, y1i = cx + r_in * math.sin(a1), cy - r_in * math.cos(a1)
    x0i, y0i = cx + r_in * math.sin(a0), cy - r_in * math.cos(a0)
    return (
        f"M {x0o:.2f} {y0o:.2f} A {r_out:.2f} {r_out:.2f} 0 {large} 1 {x1o:.2f} {y1o:.2f} "
        f"L {x1i:.2f} {y1i:.2f} A {r_in:.2f} {r_in:.2f} 0 {large} 0 {x0i:.2f} {y0i:.2f} Z"
    )


def render_chart_svg(
    chart_type: str,
    data: list[dict[str, Any]],
    *,
    title: str = "",
    center_value: str = "",
    unit: str = "%",
    palette: dict[str, Any] | None = None,
    mood: str | None = None,
    width: int = 860,
    uid: str = "v4c",
) -> str:
    ctype = (chart_type or "bar").strip().lower()
    if ctype not in CHART_TYPES:
        raise ValueError(f"Unsupported chart_type '{chart_type}'. Choose from {CHART_TYPES}")
    if not data:
        raise ValueError("Chart data list cannot be empty.")

    pal = palette or get_mood_palette(mood)
    is_dark = bool(pal.get("dark", False))
    ink = pal["ink"]
    muted = pal["muted"]
    track = "rgba(255,255,255,0.12)" if is_dark else "rgba(15,23,42,0.07)"
    cols = _series_colors(pal["accent"], len(data), is_dark)

    items = []
    for idx, raw in enumerate(data):
        items.append({
            "label": str(raw.get("label", f"项 {idx + 1}")).strip(),
            "value": float(raw.get("value", 0)),
            "max": float(raw.get("max", 100)),
            "color": str(raw.get("color") or cols[idx]),
        })

    if ctype == "bar":
        top_y = 46 if title else 10
        row_h = 54
        h = top_y + len(items) * row_h + 10
        max_v = max(max(it["value"] for it in items), 1e-6)
        parts = []
        if title:
            parts.append(
                f'<text x="4" y="28" fill="{ink}" font-family="var(--font-sans)" font-size="25" font-weight="800">{_esc(title)}</text>'
            )
        bar_x = 185
        bar_max_w = width - bar_x - 135
        for i, it in enumerate(items):
            yy = top_y + i * row_h
            val = max(0.0, it["value"])
            bw = 0.0 if val <= 1e-9 else max(4.0, (val / max_v) * bar_max_w)
            fill_rect = (
                f'<rect x="{bar_x}" y="{yy + 8}" width="{bw:.1f}" height="24" rx="12" fill="{it["color"]}"/>'
                if bw > 0.0
                else ""
            )
            parts.append(
                f'<text x="4" y="{yy + 28}" fill="{ink}" font-family="var(--font-sans)" font-size="25" font-weight="700">{_esc(it["label"])}</text>'
                f'<rect x="{bar_x}" y="{yy + 8}" width="{bar_max_w}" height="24" rx="12" fill="{track}"/>'
                f'{fill_rect}'
                f'<text x="{bar_x + bar_max_w + 16}" y="{yy + 29}" fill="{it["color"]}" font-family="var(--font-numeric)" font-size="30" font-weight="700">{_esc(_fmt_num(it["value"], unit))}</text>'
            )
        return f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {width} {h}" width="100%" style="display:block;height:auto;">{"".join(parts)}</svg>'

    if ctype == "kpi":
        cols_n = min(4, max(1, len(items)))
        rows_n = (len(items) + cols_n - 1) // cols_n
        row_h_kpi = 236
        h = rows_n * row_h_kpi
        cell_w = width / cols_n
        r = 66.0
        circ = math.tau * r
        parts = []
        for i, it in enumerate(items):
            r_idx, c_idx = divmod(i, cols_n)
            cx = cell_w * (c_idx + 0.5)
            cy = r_idx * row_h_kpi + 92.0
            val = max(0.0, it["value"])
            frac = 0.0 if val <= 1e-9 else min(1.0, val / max(1e-6, it["max"]))
            dash = frac * circ
            arc_svg = (
                f'<circle cx="{cx:.1f}" cy="{cy:.1f}" r="{r}" fill="none" stroke="{it["color"]}" stroke-width="14" '
                f'stroke-linecap="round" stroke-dasharray="{dash:.1f} {circ:.1f}" transform="rotate(-90 {cx:.1f} {cy:.1f})"/>'
                if dash > 0.2
                else ""
            )
            parts.append(
                f'<circle cx="{cx:.1f}" cy="{cy:.1f}" r="{r}" fill="none" stroke="{track}" stroke-width="14"/>'
                f'{arc_svg}'
                f'<text x="{cx:.1f}" y="{cy + 11:.1f}" text-anchor="middle" fill="{ink}" font-family="var(--font-numeric)" font-size="38" font-weight="700">{_esc(_fmt_num(it["value"], unit))}</text>'
                f'<text x="{cx:.1f}" y="{cy + r + 42:.1f}" text-anchor="middle" fill="{ink}" font-family="var(--font-sans)" font-size="25" font-weight="800">{_esc(it["label"])}</text>'
            )
        return f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {width} {h}" width="100%" style="display:block;height:auto;">{"".join(parts)}</svg>'

    if ctype == "donut":
        h = 270
        cx, cy, r_out, r_in = 148.0, 135.0, 112.0, 68.0
        tot = max(sum(max(0.0, it["value"]) for it in items), 1e-6)
        a = 0.0
        parts = []
        for it in items:
            da = (max(0.0, it["value"]) / tot) * math.tau
            if da > 0.005:
                parts.append(f'<path d="{_arc_path(cx, cy, r_out, r_in, a, a + max(0.01, da - 0.02))}" fill="{it["color"]}"/>')
            a += da
        cv = center_value or _fmt_num(tot, unit)
        parts.append(
            f'<text x="{cx}" y="{cy + 10}" text-anchor="middle" fill="{ink}" font-family="var(--font-numeric)" font-size="38" font-weight="700">{_esc(cv)}</text>'
        )
        lx = 310
        row_h = min(52, int(230 / max(1, len(items))))
        start_y = max(28, int(135 - (len(items) * row_h) / 2 + 16))
        for i, it in enumerate(items):
            yy = start_y + i * row_h
            parts.append(
                f'<rect x="{lx}" y="{yy - 16}" width="18" height="18" rx="4" fill="{it["color"]}"/>'
                f'<text x="{lx + 30}" y="{yy}" fill="{ink}" font-family="var(--font-sans)" font-size="25" font-weight="700">{_esc(it["label"])}</text>'
                f'<text x="{width - 12}" y="{yy}" text-anchor="end" fill="{it["color"]}" font-family="var(--font-numeric)" font-size="29" font-weight="700">{_esc(_fmt_num(it["value"], unit))}</text>'
            )
        return f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {width} {h}" width="100%" style="display:block;height:auto;">{"".join(parts)}</svg>'

    # radar
    h = 310
    cx, cy, r_max = width / 2.0, 158.0, 102.0
    n = max(3, len(items))
    parts = []
    for ring in (0.35, 0.68, 1.0):
        pts = " ".join(
            f"{cx + r_max * ring * math.sin(i * math.tau / n):.1f},{cy - r_max * ring * math.cos(i * math.tau / n):.1f}"
            for i in range(n)
        )
        parts.append(f'<polygon points="{pts}" fill="none" stroke="{track}" stroke-width="1.5"/>')
    d_pts = []
    for i, it in enumerate(items):
        ang = i * math.tau / n
        sa, ca = math.sin(ang), math.cos(ang)
        frac = max(0.0, min(1.0, max(0.0, it["value"]) / max(1e-6, it["max"])))
        dx, dy = cx + r_max * frac * sa, cy - r_max * frac * ca
        d_pts.append(f"{dx:.1f},{dy:.1f}")
        lx, ly = cx + (r_max + 32) * sa, cy - (r_max + 28) * ca
        anch = "middle" if abs(sa) < 0.22 else ("start" if sa > 0 else "end")
        parts.append(
            f'<text x="{lx:.1f}" y="{ly:.1f}" text-anchor="{anch}" fill="{ink}" font-family="var(--font-sans)" font-size="23" font-weight="700">{_esc(it["label"])} {_esc(_fmt_num(it["value"], unit))}</text>'
        )
    acc = pal["accent"]
    parts.append(f'<polygon points="{" ".join(d_pts)}" fill="{acc}" fill-opacity="0.22" stroke="{acc}" stroke-width="3"/>')
    return f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {width} {h}" width="100%" style="display:block;height:auto;">{"".join(parts)}</svg>'
