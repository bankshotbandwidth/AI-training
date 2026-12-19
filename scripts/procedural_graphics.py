#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
100% Offline Procedural Visual Engine for `byd-poster-maker-v3`.
Pure Python stdlib + Pillow (zero external pip deps, zero network calls):
  1. Precision Data Visualization (`render_chart_svg`):
     - `donut` : Annular proportion chart with sheen gradients & collision-free legend
     - `bar`   : Horizontal rounded gradient bar comparison chart
     - `kpi`   : Adaptive multi-row circular progress rings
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
from decimal import Decimal, InvalidOperation
from fractions import Fraction
from functools import lru_cache
import json
import re
import uuid
from xml.etree import ElementTree as ET
import html as html_lib
import math
import random
import time
from pathlib import Path
from typing import Any

from color_extractor import get_mood_palette, _contrast_ratio

if __package__:
    from .canvas_facts import ASPECT_PRESETS
else:
    from canvas_facts import ASPECT_PRESETS

ASPECT_DIMS = ASPECT_PRESETS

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


def _chart_series(pal, count, categorical, custom=False):
    """Shared measure = one ink. Only parts of a whole need category keys."""
    accent = _hex_to_rgb(pal.get("detail", pal["accent"]))
    surface = _hex_to_rgb(pal["surface"])
    ink = _hex_to_rgb(pal["ink"])
    dark = pal["dark"]

    def tone(rgb):
        h, l, saturation = colorsys.rgb_to_hls(*(v/255 for v in rgb))
        l = max(.58, min(.76, l)) if dark else max(.32, min(.49, l))
        rgb = tuple(round(v*255) for v in colorsys.hls_to_rgb(h, l, min(.44, saturation)))
        for weight in (0, .1, .2, .35, .5, 1):
            candidate = _mix_rgb(rgb, ink, weight)
            if _contrast_ratio(candidate, surface) >= 3.2:
                return _rgb_to_hex(candidate)
        return _rgb_to_hex(ink)

    primary = pal["accent"] if custom else tone(accent)
    if not categorical:
        return [primary] * count
    # Choose the next most distinguishable swatch from quiet material colours.
    # A user-supplied per-item colour is applied unchanged in _prepare_items.
    keys = [primary]
    swatches = [tone(_hex_to_rgb(c)) for c in (
        "#B08254", "#507C83", "#8E5060", "#555E70", "#7A895F", "#A95537",
        "#89725F", "#396158", "#725B79", "#697997", "#AC796E", "#656645")]
    while swatches and len(keys) < count:
        def distance(c):
            return min(math.dist(_hex_to_rgb(c), _hex_to_rgb(k)) for k in keys)
        choice = max(swatches, key=distance)
        keys.append(choice)
        swatches.remove(choice)
    # Very long legends keep the same order and alternate shades in each group.
    base = keys[:]
    for i in range(len(base), count):
        shade = (i // len(base) * .17) % .35
        keys.append(tone(_mix_rgb(_hex_to_rgb(base[i % len(base)]), ink, shade)))
    return keys


def _decimal(value: Any, field: str) -> Decimal:
    try:
        number = Decimal(str(value))
    except InvalidOperation:
        raise ValueError(f"{field}: expected a finite number") from None
    if not number.is_finite():
        raise ValueError(f"{field}: expected a finite number")
    # Bound expansion of scientific notation and reject values outside SVG precision.
    if abs(number.as_tuple().exponent) > 100 or len(number.as_tuple().digits) > 100:
        raise ValueError(f"{field}: unsupported precision")
    return number


def _fmt_num(val: Decimal, unit: str = "") -> str:
    return f"{val:f}{unit}"


def _esc(s: Any) -> str:
    return html_lib.escape(str(s), quote=True)


@lru_cache(maxsize=8)
def _chart_font(size: int):
    from PIL import ImageFont
    path = Path(__file__).resolve().parents[1] / "assets/fonts/NotoSansSC-Variable.woff2"
    try:
        font = ImageFont.truetype(str(path), size)
        font.set_variation_by_axes([800])
        return font
    except (OSError, AttributeError, ValueError):
        # Some FreeType builds lack WOFF2. Reserve a full em per glyph.
        return None


def _measure(text: str, size: int) -> float:
    font = _chart_font(size)
    return font.getlength(text) * 1.06 if font else len(text) * size


def _wrap(text: str, size: int, space: float) -> list[str]:
    if not text:
        return []
    if _measure(text, size) <= space:
        return [text]
    lines, line = [], ""
    for char in text:
        if line and _measure(line + char, size) > space:
            lines.append(line)
            line = ""
        line += char
    return lines + [line]


def _item_tag(it: dict) -> str:
    return f'<g data-item-id="{_esc(it["id"])}" data-value="{it["value"]:f}">'


def _kpi_columns(items, width, unit):
    # Allow a second line for a label. Use a horizontal layout if even two
    # columns would be too narrow or progress cannot fit inside its ring.
    n = len(items)
    for cols in range(min(4, n), min(2, n) - 1, -1):
        space = width / cols
        if space < 200:
            continue
        if all(len(_wrap(it["label"], 25, space - 24)) <= 2 and
               _measure(it["sub"], 20) <= space - 24 and
               _measure(_fmt_num(it["value"], unit), 28) <= 144 for it in items):
            rows = math.ceil(n / cols)
            return math.ceil(n / rows)
    return 0


def _prepare_items(data):
    items, ids = [], set()
    for idx, raw in enumerate(data):
        where = f"items[{idx}]"
        if not isinstance(raw, dict):
            raise ValueError(f"{where}: expected an object")
        key = str(raw.get("id", idx + 1))
        if not key.strip() or raw.get("id", key) is None or key in ids:
            raise ValueError(f"{where}.id: missing or duplicate ID")
        ids.add(key)
        if "value" not in raw or raw["value"] is None:
            raise ValueError(f"{where}.value: missing value")
        val = _decimal(raw["value"], where + ".value")
        limit = _decimal(raw["max"], where + ".max") if "max" in raw else None
        if limit is not None and limit <= 0:
            raise ValueError(f"{where}.max: must be positive")
        label = str(raw.get("label", f"项 {idx + 1}")).strip()
        if not label or raw.get("label", label) is None:
            raise ValueError(f"{where}.label: empty label")
        color = raw.get("color") or None
        if color is not None and (not isinstance(color, str) or not re.fullmatch(r"#[a-fA-F0-9]{3}(?:[a-fA-F0-9]{3})?", color)):
            raise ValueError(f"{where}.color: expected a hex color")
        items.append(dict(id=key, label=label, value=val, sub=str(raw.get("sub") or "").strip(),
                          max=limit, color=color))
    return items


def _chart_ink(color, surface, fallback):
    """Keep category colors on geometry even if their text needs higher contrast."""
    return color if _contrast_ratio(_hex_to_rgb(color), _hex_to_rgb(surface)) >= 4.5 else fallback


def render_chart_svg(
    chart_type: str,
    data: list[dict[str, Any]],
    *,
    title: str = "",
    center_value: str = "",
    unit: str | None = None,
    mood: str | None = None,
    accent: str | None = None,
    dark: bool | None = None,
    width: int = 920,
    uid_prefix: str = "pc",
    mode: str | None = None,
) -> str:
    """Return inline SVG with an auditable, non-visual source and render summary."""
    requested = chart_type.strip().lower()
    if requested not in CHART_TYPES or not isinstance(data, list) or not data:
        raise ValueError("Expected a supported chart type and a non-empty array of items")
    if not isinstance(width, int) or width < 240:
        raise ValueError("width: at least 240 logical pixels required")
    if mode is not None and (requested != "donut" or mode not in ("count", "share")):
        raise ValueError("mode: use count or share for donut charts only")
    if unit is None:
        unit = "" if mode == "count" else "%"
    if requested == "donut":
        percent = unit.strip() in ("%", "％")
        mode = mode or ("share" if percent else "count")
        if percent != (mode == "share"):
            raise ValueError("unit: share requires %, count requires a non-percent unit")
    if accent and not re.fullmatch(r"#[a-fA-F0-9]{3}(?:[a-fA-F0-9]{3})?", accent):
        raise ValueError("accent: expected a hex color")
    uid = re.sub(r"[^a-zA-Z0-9_-]", "_", uid_prefix or "pc") + "_" + uuid.uuid4().hex[:16]
    mood = mood or "01_crisp_gallery"
    pal = _resolve_palette(mood=mood, accent=accent, dark=dark)
    is_dark = bool(pal["dark"])
    ink, muted = pal["ink"], pal["muted"]
    if dark is False and sum(_hex_to_rgb(ink)) > 510:
        ink, muted, pal["surface"] = "#0D1B35", "#4B6082", "#FFFFFF"
        pal["ink"] = ink
    track = "rgba(255,255,255,0.10)" if is_dark else "rgba(15,23,42,0.065)"
    items = _prepare_items(data)
    for item in items:
        if requested == "kpi" and item["sub"] == _fmt_num(item["value"], unit):
            # Some callers repeat the formatted center value in the optional caption.
            item["sub"] = ""
    actual, reason = requested, None

    if requested == "donut":
        total = Fraction(0)
        for idx, it in enumerate(items):
            if it["value"] < 0:
                raise ValueError(f"items[{idx}].value: negative sector")
            if it["max"] is not None and (mode == "count" or it["max"] != 100):
                raise ValueError(f"items[{idx}].max: incompatible with donut scale")
            total += Fraction(it["value"])
            if mode == "share" and total > 100:
                raise ValueError(f"items[{idx}].value: shares exceed 100%")
        if mode == "count" and total == 0:
            raise ValueError(f"items[0..{len(items)-1}].value: count total must be positive")
        if mode == "share" and total < 100:
            actual, reason = "bar", "INCOMPLETE_SHARE"
        elif (width < 600
              or _measure(center_value, 34) > 148
              or any(_measure(it["label"], 25) + _measure(_fmt_num(it["value"], unit), 30)
                     > width - 480 or it["sub"] for it in items)):
            actual, reason = "bar", "LEGEND_SPACE"
    elif requested in ("kpi", "radar"):
        if requested == "radar" and len(items) < 3:
            raise ValueError("items: radar requires at least 3 dimensions")
        default_max = 100 if requested == "kpi" or unit.strip() in ("%", "％") else max(
            (it["value"] for it in items), default=0)
        if default_max <= 0:
            default_max = 1
        for it in items:
            it["limit"] = it["max"] or default_max
        if any(it["value"] < 0 or it["value"] > it["limit"] for it in items):
            actual, reason = "bar", "OUTSIDE_SCALE"
        elif requested == "kpi":
            cols = _kpi_columns(items, width, unit)
            if not cols:
                actual, reason = "bar", "KPI_SPACE"
        elif len(items) > 10 or _measure(title, 28) > width - 32 or any(
                _measure(it["label"] + " " + _fmt_num(it["value"], unit), 24) > width/2 - 196
                or it["sub"] for it in items):
            actual, reason = "bar", "RADAR_SPACE"

    colors = _chart_series(pal, len(items), actual == "donut", custom=bool(accent))
    for item, color in zip(items, colors):
        item["color"] = item["color"] or color
        item["ink"] = _chart_ink(item["color"], pal["surface"], ink)

    if actual == "donut":
        svg = _render_donut_svg(items, title, center_value, unit, width, ink, muted, pal["surface"],
                                "rgba(255,255,255,0.05)" if is_dark else "rgba(15,23,42,0.032)",
                                track, is_dark, uid)
    elif actual == "bar":
        heading = title
        if requested == "donut" and center_value:
            heading = f"{title} {center_value}".strip()
        svg = _render_bar_svg(items, heading, unit, width, ink, muted, track, uid)
    elif actual == "kpi":
        svg = _render_kpi_svg(items, title, unit, width, ink, muted, track, uid, cols)
    else:
        svg = _render_radar_svg(items, title, unit, width, ink, muted, colors[0], is_dark, uid)

    # The chart may be embedded before the model chooses its surrounding card.
    # Keep text and its own opaque surface together across light/dark layouts.
    svg = svg.replace('style="display:block;', f'style="display:block;background-color:{pal["surface"]};'
                      'border-radius:12px;', 1)
    # Check the emitted SVG, not the number of records passed to the renderer.
    try:
        nodes = ET.fromstring(svg).findall(".//*[@data-item-id]")
    except ET.ParseError as exc:
        raise ValueError("Invalid SVG content") from exc
    if [node.get("data-item-id") for node in nodes] != [it["id"] for it in items]:
        raise ValueError("CHART_ITEM_MISMATCH")
    for idx, (node, it) in enumerate(zip(nodes, items)):
        visible = "".join(node.itertext())
        if it["label"] not in visible or _fmt_num(it["value"], unit) not in visible:
            raise ValueError(f"items[{idx}]: CHART_CONTENT_MISMATCH")
    source = [{k: v for k, v in it.items() if v is not None and k in ("id", "label", "value", "max", "sub")}
              for it in items]
    for record, raw in zip(source, data):
        if raw.get("color"):
            record["color"] = raw["color"]
    info = dict(requested_type=requested, actual_type=actual, fallback_reason=reason,
                input_count=len(data), rendered_count=len(nodes), mode=mode, unit=unit,
                palette=dict(mood=mood, accent=pal["accent"], dark=is_dark, surface=pal["surface"],
                             series=[it["color"] for it in items]),
                title=title, center_value=center_value, source=source)
    meta = _esc(json.dumps(info, ensure_ascii=False, default=str, separators=(",", ":")))
    return svg.replace(">", f'><metadata>{meta}</metadata>', 1)


def chart_metadata(svg: str) -> dict:
    return json.loads(ET.fromstring(svg).findtext("{*}metadata"))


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
    # Small sets can use the extra room for larger type without changing arc geometry.
    roomy = len(items) <= 5 and all(
        _measure(it["label"], 34) + _measure(_fmt_num(it["value"], unit), 38) <= width - 480
        for it in items)
    label_size, number_size = (34, 38) if roomy else (25, 30)
    row_h = 72 if roomy else 56
    row_gap = 12
    legend_h = n * row_h + max(0, n - 1) * row_gap
    height = max(360, legend_h + 44)
    # A long heading need not force a change of chart type.
    heading = _wrap(title, 28, width-32) if _measure(title, 20 if center_value else 24) > 150 else []
    header_h = len(heading) * 44
    header = "".join(f'<text x="16" y="{i*44+32}" fill="{ink}" font-family="var(--font-sans)" '
                     f'font-size="28" font-weight="900">{_esc(line)}</text>' for i,line in enumerate(heading))

    cx = 186.0
    cy = height / 2.0
    r_out = 148.0
    r_in = 82.0
    total = sum(Fraction(it["value"]) for it in items)

    defs = [
        f'<filter id="{uid}_sh" x="-15%" y="-15%" width="130%" height="130%">'
        f'<feDropShadow dx="0" dy="6" stdDeviation="8" flood-color="#0B1320" flood-opacity="{0.30 if is_dark else 0.10}"/>'
        f"</filter>"
    ]
    slices = []
    slice_labels = []
    angle = 0.0
    for idx, it in enumerate(items):
        if not it["value"]:
            continue
        portion = Fraction(it["value"]) / total
        frac = float(portion)
        sweep = frac * math.tau
        c_rgb = _hex_to_rgb(it["color"])
        c_hi = _rgb_to_hex(_shift_hsl(c_rgb, dl=0.02))
        c_lo = _rgb_to_hex(_shift_hsl(c_rgb, dl=-0.02))
        gid = f"{uid}_dg{idx}"
        defs.append(
            f'<linearGradient id="{gid}" x1="0%" y1="0%" x2="100%" y2="100%">'
            f'<stop offset="0%" stop-color="{c_hi}"/><stop offset="100%" stop-color="{c_lo}"/>'
            f"</linearGradient>"
        )
        mr = (r_out + r_in) / 2
        circ = math.tau * mr
        slices.append(
            f'<circle cx="{cx}" cy="{cy}" r="{mr}" fill="none" stroke="url(#{gid})" '
            f'pathLength="{circ:.14g}" stroke-width="{r_out-r_in}" stroke-linecap="butt" stroke-dasharray="{frac*circ:.14g} {circ:.14g}" '
            f'transform="rotate({math.degrees(angle)-90:.14g} {cx} {cy})"/>')
        if unit.strip() in ("%", "％"):
            pct_txt = _fmt_num(it["value"], unit)
        else:
            # Counts determine sector geometry. Display the original amounts in the legend.
            pct_txt = ""
        if pct_txt and frac >= 0.085 and _measure(pct_txt, 22) < r_out-r_in-2:
            mid_a = angle + sweep / 2.0
            lx = cx + mr * math.sin(mid_a)
            ly = cy - mr * math.cos(mid_a)
            label_ink = max(("#FFFFFF", "#000000"), key=lambda c: _contrast_ratio(_hex_to_rgb(c), c_rgb))
            slice_labels.append(
                f'<text x="{lx:.1f}" y="{ly:.1f}" text-anchor="middle" dominant-baseline="central" '
                f'fill="{label_ink}" font-family="var(--font-numeric, var(--font-sans))" font-size="22" font-weight="900">{_esc(pct_txt)}</text>'
            )
        angle += sweep

    # Center medallion
    center_parts = [
        f'<circle cx="{cx:.1f}" cy="{cy:.1f}" r="{r_in - 6:.1f}" fill="{surface}"/>',
    ]
    c_title = "" if heading else title or "占比分布"
    center_size = 32 if _measure(c_title, 32) <= 146 else 24
    if center_value and heading:
        center_parts.append(
            f'<text x="{cx}" y="{cy}" text-anchor="middle" dominant-baseline="central" '
            f'fill="{ink}" font-family="var(--font-numeric,var(--font-sans))" font-size="34" '
            f'font-weight="900">{_esc(center_value)}</text>')
    elif center_value:
        center_parts.append(
            f'<text x="{cx:.1f}" y="{cy - 12:.1f}" text-anchor="middle" dominant-baseline="central" '
            f'fill="{ink}" font-family="var(--font-numeric, var(--font-sans))" font-size="34" font-weight="900">{_esc(center_value)}</text>'
        )
        center_parts.append(
            f'<text x="{cx:.1f}" y="{cy + 22:.1f}" text-anchor="middle" dominant-baseline="central" '
            f'fill="{muted}" font-family="var(--font-sans)" font-size="20" font-weight="700">{_esc(c_title)}</text>'
        )
    elif c_title:
        center_parts.append(
            f'<text x="{cx:.1f}" y="{cy:.1f}" text-anchor="middle" dominant-baseline="central" '
            f'fill="{ink}" font-family="var(--font-sans)" font-size="{center_size}" font-weight="900">{_esc(c_title)}</text>'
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
        val_color = _chart_ink(val_color, surface, ink)
        legend_parts.append(_item_tag(it) +
            f'<rect x="{lx0}" y="{ry:.1f}" width="{lw}" height="{row_h}" rx="14" fill="{row_bg}" stroke="{row_border}" stroke-width="1.2"/>'
            f'<circle cx="{lx0 + 26}" cy="{ry + row_h / 2:.1f}" r="9" fill="{it["color"]}"/>'
            f'<text x="{lx0 + 48}" y="{ry + row_h / 2:.1f}" dominant-baseline="central" '
            f'fill="{ink}" font-family="var(--font-sans)" font-size="{label_size}" font-weight="700">{_esc(it["label"])}</text>'
            f'<text x="{lx0 + lw - 22}" y="{ry + row_h / 2:.1f}" text-anchor="end" dominant-baseline="central" '
            f'fill="{val_color}" font-family="var(--font-numeric, var(--font-sans))" font-size="{number_size}" font-weight="900">{_esc(val_txt)}</text></g>'
        )

    return (
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {width} {height+header_h}" '
        f'width="100%" style="display:block;height:auto;overflow:visible;" role="img" aria-label="{_esc(title or c_title)}">'
        f'<defs>{"".join(defs)}</defs>{header}<g transform="translate(0 {header_h})">'
        f'<g filter="url(#{uid}_sh)">{"".join(slices)}</g>'
        f'{"".join(slice_labels)}'
        f'{"".join(center_parts)}'
        f'{"".join(legend_parts)}</g>'
        f"</svg>"
    )


def _render_bar_svg(items, title, unit, width, ink, muted, track_fill, uid):
    x, span = 16, width - 32
    lo = min(Decimal(0), *(it["value"] for it in items))
    hi = max(Decimal(100 if unit.strip() in ("%", "％") else 0),
             *(it["value"] for it in items), *(it["max"] or 0 for it in items))
    # One common signed scale. Negative bars extend left from the same zero.
    domain = Fraction(hi) - Fraction(lo) or 1
    zero = x + float(-Fraction(lo) / domain) * span
    defs, parts = [], []
    roomy = len(items) <= 5 and all(
        _measure(it["label"], 34) + _measure(_fmt_num(it["value"], unit), 38) <= span - 96
        for it in items)
    label_size, number_size = (34, 38) if roomy else (25, 30)
    y = 12
    for line in _wrap(title, 28, span):
        parts.append(f'<text x="{x}" y="{y+25}" fill="{ink}" font-family="var(--font-sans)" '
                     f'font-size="28" font-weight="900">{_esc(line)}</text>')
        y += 42
    for idx, it in enumerate(items):
        gid = f"{uid}_bg{idx}"
        color = it["color"]
        high = _rgb_to_hex(_shift_hsl(_hex_to_rgb(color), dl=0.025))
        defs.append(f'<linearGradient id="{gid}"><stop stop-color="{color}"/>'
                    f'<stop offset="100%" stop-color="{high}"/></linearGradient>')
        delta = float(Fraction(it["value"]) / domain) * span
        val = _fmt_num(it["value"], unit)
        value_width = _measure(val, number_size)
        if value_width > span:
            raise ValueError(f"items[{idx}].value: insufficient chart width")
        stacked = span - value_width < 170
        space = span - 26 if stacked else span - value_width - 52
        parts.append(_item_tag(it))
        parts.append(f'<circle cx="{x+8}" cy="{y+19}" r="7" fill="{color}"/>')
        value_y = y + 19
        for line in _wrap(it["label"], label_size, space):
            parts.append(f'<text x="{x+26}" y="{y+19}" dominant-baseline="central" fill="{ink}" '
                         f'font-family="var(--font-sans)" font-size="{label_size}" font-weight="800">{_esc(line)}</text>')
            y += 50 if roomy else 40
        if stacked:
            value_y = y + 19
            y += 36
        parts.append(f'<text x="{x+span}" y="{value_y}" text-anchor="end" dominant-baseline="central" '
                     f'fill="{it["ink"]}" font-family="var(--font-numeric, var(--font-sans))" '
                     f'font-size="{number_size}" font-weight="900">{_esc(val)}</text>')
        for line in _wrap(it["sub"], 21, span-26):
            parts.append(f'<text x="{x+26}" y="{y+17}" dominant-baseline="central" fill="{muted}" font-family="var(--font-sans)" '
                         f'font-size="21">{_esc(line)}</text>')
            y += 34
        y += 10
        parts.append(f'<rect x="{x}" y="{y}" width="{span}" height="22" rx="11" fill="{track_fill}"/>')
        if delta:
            parts.append(f'<rect x="{zero+min(0,delta):.14g}" y="{y}" width="{abs(delta):.14g}" '
                         f'height="22" rx="{min(11,abs(delta)/2):.14g}" fill="url(#{gid})"/>')
        if lo < 0:
            parts.append(f'<line x1="{zero}" x2="{zero}" y1="{y-3}" y2="{y+25}" stroke="{ink}" stroke-width="2"/>')
        if it["max"] is not None:
            mark = zero + float(Fraction(it["max"]) / domain) * span
            parts.append(f'<line x1="{mark}" x2="{mark}" y1="{y}" y2="{y+22}" stroke="{ink}" stroke-width="2"/>')
        parts.append('</g>')
        y += 44
    return (
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {width} {y}" '
        f'width="100%" style="display:block;height:auto;" role="img" aria-label="{_esc(title or "数据对比")}">'
        f"<defs>{''.join(defs)}</defs>{''.join(parts)}</svg>"
    )


def _render_kpi_svg(items, title, unit, width, ink, muted, track_fill, uid, cols):
    col_w = width / cols
    # Use the actual column width for sparse KPI rows. Keep compact four-column charts.
    r = max(82,min(122,int((col_w-48)/2)))
    stroke = round(14*r/82)
    label_size = 32 if col_w>=290 and all(len(_wrap(i["label"],32,col_w-24))<=2 for i in items) else 25
    circ = math.tau * r
    defs, parts = [], []
    top = 0
    for line in _wrap(title, 28, width-32):
        parts.append(f'<text x="16" y="{top+32}" fill="{ink}" font-family="var(--font-sans)" '
                     f'font-size="28" font-weight="900">{_esc(line)}</text>')
        top += 42
    for start in range(0, len(items), cols):
        row = items[start:start+cols]
        cy = top + r + 22
        bottom = cy
        for col, it in enumerate(row):
            cx = (width - len(row)*col_w)/2 + col_w*(col+.5)
            gid = f"{uid}_kg{start+col}"
            color = it["color"]
            parts.append(_item_tag(it))
            parts.append(f'<circle cx="{cx}" cy="{cy}" r="{r}" fill="none" stroke="{track_fill}" stroke-width="{stroke}"/>')
            if it["value"]:
                dash = circ * float(it["value"] / it["limit"])
                high = _rgb_to_hex(_shift_hsl(_hex_to_rgb(color), dl=0.025))
                defs.append(f'<linearGradient id="{gid}" x2="100%" y2="100%">'
                            f'<stop stop-color="{high}"/><stop offset="100%" stop-color="{color}"/></linearGradient>')
                parts.append(f'<circle cx="{cx}" cy="{cy}" r="{r}" fill="none" stroke="url(#{gid})" '
                             f'pathLength="{circ:.14g}" stroke-width="{stroke}" stroke-linecap="butt" stroke-dasharray="{dash:.14g} {circ:.14g}" '
                             f'transform="rotate(-90 {cx} {cy})"/>')
            val = _fmt_num(it["value"], unit)
            size = next(s for s in (48, 44, 40, 36, 32, 28) if _measure(val, s) <= 2*r-20)
            parts.append(f'<text x="{cx}" y="{cy}" text-anchor="middle" dominant-baseline="central" '
                         f'fill="{ink}" font-family="var(--font-numeric, var(--font-sans))" '
                         f'font-size="{size}" font-weight="900">{_esc(val)}</text>')
            y = cy + r + 38
            for line in _wrap(it["label"], label_size, col_w - 24):
                parts.append(f'<text x="{cx}" y="{y}" text-anchor="middle" dominant-baseline="central" '
                             f'fill="{ink}" font-family="var(--font-sans)" font-size="{label_size}" font-weight="800">{_esc(line)}</text>')
                y += label_size+15
            if it["sub"]:
                parts.append(f'<text x="{cx}" y="{y}" text-anchor="middle" dominant-baseline="central" '
                             f'fill="{muted}" font-family="var(--font-sans)" font-size="20">{_esc(it["sub"])}</text>')
                y += 34
            parts.append('</g>')
            bottom = max(y, bottom)
        top = bottom
    return (
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {width} {top}" '
        f'width="100%" style="display:block;height:auto;" role="img" aria-label="{_esc(title or "核心指标达成")}">'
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

        frac = float(it["value"] / it["limit"])
        dx = cx + r_max * frac * sa
        dy = cy - r_max * frac * ca
        data_pts.append(f"{dx:.14g},{dy:.14g}")
        dots.append(f'<circle cx="{dx:.14g}" cy="{dy:.14g}" r="6.5" fill="{accent}" stroke="#FFFFFF" stroke-width="2.5"/>')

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
        parts.append(_item_tag(it) +
            f'<text x="{lx:.1f}" y="{ly:.1f}" text-anchor="{anchor}" dominant-baseline="central" '
            f'fill="{ink}" font-family="var(--font-sans)" font-size="24" font-weight="800">{_esc(it["label"])} '
            f'<tspan fill="{ink}" font-family="var(--font-numeric, var(--font-sans))" font-size="24" font-weight="900">{_esc(val_txt)}</tspan></text></g>'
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
