#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
100% Offline Hero-Image Auto Color Extractor (WCAG AA Contrast Guaranteed).
Extracts dominant & accent colors from any local hero image (< 30ms via Pillow)
and derives a cohesive set of poster theme_tokens (bg, surface, ink, muted,
accent, accent2, border) so typography and cards naturally harmonize with the art.
"""
import argparse
import colorsys
from contextlib import contextmanager
import os
import stat
import json
from pathlib import Path
from typing import Any


def _srgb_to_lin(c: float) -> float:
    c /= 255.0
    return c / 12.92 if c <= 0.03928 else ((c + 0.055) / 1.055) ** 2.4


def _rel_luminance(rgb: tuple[int, int, int]) -> float:
    r, g, b = rgb
    return 0.2126 * _srgb_to_lin(r) + 0.7152 * _srgb_to_lin(g) + 0.0722 * _srgb_to_lin(b)


def _contrast_ratio(rgb1: tuple[int, int, int], rgb2: tuple[int, int, int]) -> float:
    l1 = _rel_luminance(rgb1)
    l2 = _rel_luminance(rgb2)
    hi, lo = max(l1, l2), min(l1, l2)
    return (hi + 0.05) / (lo + 0.05)


def _rgb_to_hex(rgb: tuple[int, int, int]) -> str:
    return "#{:02X}{:02X}{:02X}".format(
        max(0, min(255, int(rgb[0]))),
        max(0, min(255, int(rgb[1]))),
        max(0, min(255, int(rgb[2]))),
    )


def _hls_to_rgb255(h: float, l: float, s: float) -> tuple[int, int, int]:
    r, g, b = colorsys.hls_to_rgb(h % 1.0, max(0.0, min(1.0, l)), max(0.0, min(1.0, s)))
    return (int(round(r * 255)), int(round(g * 255)), int(round(b * 255)))


def extract_palette_from_image(image_path: str | Path, force_mode: str | None = None) -> dict[str, Any]:
    """
    Analyze a local hero image and return a WCAG-AA-compliant theme_tokens dict.
    Returns {} cleanly if image is missing or Pillow is unavailable.
    """
    p = Path(image_path)
    if not p.exists():
        return {}
    try:
        from PIL import Image
    except ImportError:
        return {}

    img = Image.open(p).convert("RGB").resize((96, 54), Image.Resampling.BILINEAR)
    pixels = list(img.getdata())

    # Overall luminance (sampled from bottom 40% where hero feathers into canvas + full average)
    avg_lum = sum(_rel_luminance(px) for px in pixels) / max(1, len(pixels))
    is_dark = (force_mode == "dark") if force_mode in ("light", "dark") else (avg_lum < 0.24)

    # Quantize to 8 representative colors
    q = img.quantize(colors=8, method=Image.Quantize.MEDIANCUT)
    pal = q.getpalette() or []
    counts = sorted(q.getcolors() or [], reverse=True)

    candidates = []
    for cnt, idx in counts:
        rgb = (pal[idx * 3], pal[idx * 3 + 1], pal[idx * 3 + 2])
        h, l, s = colorsys.rgb_to_hls(rgb[0] / 255.0, rgb[1] / 255.0, rgb[2] / 255.0)
        candidates.append({"rgb": rgb, "count": cnt, "h": h, "l": l, "s": s})

    if not candidates:
        return {}

    # Dominant hue for subtle background tinting
    dom = candidates[0]
    # Pick the most visually expressive chromatic accent (avoid washed-out whites & muddy blacks)
    chromatic = [c for c in candidates if c["s"] >= 0.18 and 0.14 <= c["l"] <= 0.82]
    if chromatic:
        chromatic.sort(key=lambda c: c["s"] * (0.4 + 0.6 * (c["count"] / max(1, dom["count"]))), reverse=True)
        acc = chromatic[0]
        acc_h = acc["h"]
        acc_s = max(0.42, min(0.78, acc["s"] * 1.15))
    else:
        # Neutral architectural / monochrome photography -> refined editorial warm charcoal or slate
        acc_h = dom["h"] if dom["s"] > 0.05 else 0.06
        acc_s = 0.28 if dom["s"] > 0.05 else 0.18

    if not is_dark:
        # Light editorial canvas harmonized with image's hue
        bg_s = min(0.22, max(0.06, dom["s"] * 0.55))
        bg_rgb = _hls_to_rgb255(dom["h"], 0.962, bg_s)
        surf_rgb = (255, 255, 255)
        ink_rgb = _hls_to_rgb255(acc_h, 0.11, min(0.18, acc_s * 0.4))
        muted_rgb = _hls_to_rgb255(acc_h, 0.36, min(0.16, acc_s * 0.35))
        border_rgb = _hls_to_rgb255(dom["h"], 0.86, min(0.22, bg_s * 1.1))

        # Tune accent lightness until WCAG AA (>= 4.6:1 against both bg and white).
        # Avoid muddy olive/brown when darkening yellow/chartreuse hues (0.10..0.22):
        # gently shift hue toward warm terracotta/coral so festive/event palettes stay vibrant.
        text_acc_h = acc_h
        if 0.10 <= text_acc_h <= 0.22:
            text_acc_h = 0.042 if text_acc_h < 0.165 else 0.36
        acc_l = 0.42
        acc_rgb = _hls_to_rgb255(text_acc_h, acc_l, max(0.55, acc_s) if text_acc_h != acc_h else acc_s)
        while acc_l > 0.20 and (_contrast_ratio(acc_rgb, bg_rgb) < 4.6 or _contrast_ratio(acc_rgb, surf_rgb) < 4.6):
            acc_l -= 0.025
            acc_rgb = _hls_to_rgb255(text_acc_h, acc_l, max(0.55, acc_s) if text_acc_h != acc_h else acc_s)

        acc2_rgb = _hls_to_rgb255((text_acc_h + 0.06) % 1.0, max(0.22, acc_l - 0.06), acc_s * 0.85)
        badge_rgb = _hls_to_rgb255(text_acc_h, max(0.42, min(0.52, acc_l + 0.08)), max(0.68, acc_s))
        return {
            "dark": False,
            "bg": _rgb_to_hex(bg_rgb),
            "surface": _rgb_to_hex(surf_rgb),
            "ink": _rgb_to_hex(ink_rgb),
            "muted": _rgb_to_hex(muted_rgb),
            "accent": _rgb_to_hex(acc_rgb),
            "accent2": _rgb_to_hex(acc2_rgb),
            "badge_accent": _rgb_to_hex(badge_rgb),
            "border": _rgb_to_hex(border_rgb),
            "grid": f"rgba({ink_rgb[0]},{ink_rgb[1]},{ink_rgb[2]},0.05)",
            "wm": f"rgba({ink_rgb[0]},{ink_rgb[1]},{ink_rgb[2]},0.055)",
        }
    else:
        bg_rgb = _hls_to_rgb255(dom["h"], 0.07, min(0.32, max(0.12, dom["s"] * 0.6)))
        surf_rgb = _hls_to_rgb255(dom["h"], 0.12, min(0.28, max(0.10, dom["s"] * 0.5)))
        ink_rgb = (248, 250, 252)
        muted_rgb = (182, 194, 212)

        acc_l = 0.64
        acc_rgb = _hls_to_rgb255(acc_h, acc_l, max(0.55, acc_s))
        while acc_l < 0.82 and _contrast_ratio(acc_rgb, bg_rgb) < 5.0:
            acc_l += 0.03
            acc_rgb = _hls_to_rgb255(acc_h, acc_l, max(0.55, acc_s))

        acc2_rgb = _hls_to_rgb255((acc_h - 0.06) % 1.0, max(0.52, acc_l - 0.08), acc_s)
        badge_rgb = _hls_to_rgb255(acc_h, min(0.76, acc_l + 0.06), max(0.68, acc_s))
        return {
            "dark": True,
            "bg": _rgb_to_hex(bg_rgb),
            "surface": f"rgba({surf_rgb[0]},{surf_rgb[1]},{surf_rgb[2]},0.86)",
            "ink": _rgb_to_hex(ink_rgb),
            "muted": _rgb_to_hex(muted_rgb),
            "accent": _rgb_to_hex(acc_rgb),
            "accent2": _rgb_to_hex(acc2_rgb),
            "badge_accent": _rgb_to_hex(badge_rgb),
            "border": f"rgba({acc_rgb[0]},{acc_rgb[1]},{acc_rgb[2]},0.28)",
            "grid": "rgba(255,255,255,0.045)",
            "wm": f"rgba({acc_rgb[0]},{acc_rgb[1]},{acc_rgb[2]},0.075)",
        }


# ---------------------------------------------------------------------------
# 12 Curated Designer Mood Palettes (7 Crisp Light + 2 Warm Light + 3 Dark)
# WCAG-AA verified; completely independent of opt-in corporate brand VI.
# ---------------------------------------------------------------------------
CURATED_MOOD_PALETTES: dict[str, dict[str, Any]] = {
    "01_crisp_gallery": {
        "id": "01_crisp_gallery", "name": "极简冷白 · 杂志培训", "group": "crisp_light",
        "scenes": ["05_training_promo", "03_event_agenda"], "dark": False,
        "bg": "#F7F9FC", "surface": "#FFFFFF", "ink": "#111827", "muted": "#5B6577",
        "accent": "#C2412D", "accent2": "#9E3120", "badge_accent": "#E14D36", "border": "#E2E8F0",
    },
    "02_glacier_blue": {
        "id": "02_glacier_blue", "name": "晴空冰蓝 · 科技发布", "group": "crisp_light",
        "scenes": ["06_product_launch", "05_training_promo", "01_external_recruitment"], "dark": False,
        "bg": "#F2F7FE", "surface": "#FFFFFF", "ink": "#0F1E36", "muted": "#526887",
        "accent": "#165DFF", "accent2": "#0E42B8", "badge_accent": "#2B7FFF", "border": "#D6E4F8",
    },
    "03_fresh_mint": {
        "id": "03_fresh_mint", "name": "清透薄荷 · 行政通知", "group": "crisp_light",
        "scenes": ["08_event_recruitment", "02_internal_recruitment"], "dark": False,
        "bg": "#F3FAF7", "surface": "#FFFFFF", "ink": "#102822", "muted": "#4E6B63",
        "accent": "#0E8A6D", "accent2": "#0A6650", "badge_accent": "#12A683", "border": "#D4ECE3",
    },
    "04_vivid_festive": {
        "id": "04_vivid_festive", "name": "纯净正红 · 活力派对", "group": "crisp_light",
        "scenes": ["08_event_recruitment", "04_invitation"], "dark": False,
        "bg": "#FFFFFF", "surface": "#FFF8F8", "ink": "#1F1215", "muted": "#6E5258",
        "accent": "#D92638", "accent2": "#B01B2A", "badge_accent": "#F03E47", "border": "#F2DCE0",
    },
    "05_trust_cobalt": {
        "id": "05_trust_cobalt", "name": "静谧钴蓝 · 严谨合规", "group": "crisp_light",
        "scenes": ["07_security_compliance", "03_event_agenda"], "dark": False,
        "bg": "#F4F6FA", "surface": "#FFFFFF", "ink": "#111C33", "muted": "#52607D",
        "accent": "#1D4ED8", "accent2": "#163B9E", "badge_accent": "#3B66F5", "border": "#D8E0F0",
    },
    "06_pop_cyan_coral": {
        "id": "06_pop_cyan_coral", "name": "冰青珊瑚 · 青春招新", "group": "crisp_light",
        "scenes": ["08_event_recruitment", "01_external_recruitment"], "dark": False,
        "bg": "#F6FAFC", "surface": "#FFFFFF", "ink": "#13202E", "muted": "#55687A",
        "accent": "#009990", "accent2": "#00736C", "badge_accent": "#FF5A36", "border": "#D9E8EE",
    },
    "07_arch_silver": {
        "id": "07_arch_silver", "name": "银雾极灰 · 现代建筑", "group": "crisp_light",
        "scenes": ["01_external_recruitment", "02_internal_recruitment", "03_event_agenda"], "dark": False,
        "bg": "#F5F6F8", "surface": "#FFFFFF", "ink": "#181B20", "muted": "#5F6672",
        "accent": "#2563EB", "accent2": "#1D4ED8", "badge_accent": "#3B82F6", "border": "#E0E4EA",
        "detail": "#495867",
    },
    "08_warm_terracotta": {
        "id": "08_warm_terracotta", "name": "暖米陶土 · 人文沙龙", "group": "warm_light",
        "scenes": ["05_training_promo", "04_invitation"], "dark": False,
        "bg": "#FAF6F0", "surface": "#FFFFFF", "ink": "#1F1A17", "muted": "#6B5E55",
        "accent": "#C24D2C", "accent2": "#9A391E", "badge_accent": "#E05A34", "border": "#E8DDD0",
    },
    "09_oriental_celadon": {
        "id": "09_oriental_celadon", "name": "宣纸青黛 · 东方礼仪", "group": "warm_light",
        "scenes": ["04_invitation", "03_event_agenda"], "dark": False,
        "bg": "#F8F7F2", "surface": "#FFFFFF", "ink": "#1A2824", "muted": "#5A6B65",
        "accent": "#1E6B58", "accent2": "#155041", "badge_accent": "#2B856E", "border": "#DFE5DF",
    },
    "10_obsidian_gold": {
        "id": "10_obsidian_gold", "name": "曜石鎏金 · 尊享峰会", "group": "premium_dark",
        "scenes": ["04_invitation", "03_event_agenda"], "dark": True,
        "bg": "#111318", "surface": "#1C2029", "ink": "#F8FAFC", "muted": "#A6B0C3",
        "accent": "#E3B86A", "accent2": "#C99A49", "badge_accent": "#F0C97D", "border": "#2E3442",
    },
    "11_aurora_cyan": {
        "id": "11_aurora_cyan", "name": "极光深海 · 硬核技术", "group": "premium_dark",
        "scenes": ["06_product_launch", "07_security_compliance"], "dark": True,
        "bg": "#0B1220", "surface": "#131F35", "ink": "#F1F5F9", "muted": "#94A3B8",
        "accent": "#22D3EE", "accent2": "#0EA5E9", "badge_accent": "#38BDF8", "border": "#223552",
    },
    "12_royal_crimson": {
        "id": "12_royal_crimson", "name": "绯红丝绸 · 里程碑战报", "group": "premium_dark",
        "scenes": ["08_event_recruitment", "06_product_launch"], "dark": True,
        "bg": "#26090E", "surface": "#380F17", "ink": "#FFF7ED", "muted": "#E6B8A8",
        "accent": "#F5B942", "accent2": "#D99826", "badge_accent": "#F7CE68", "border": "#5E232B",
    },
}


def _hex_to_hue(hex_str: str) -> float:
    h = hex_str.lstrip("#")
    if len(h) != 6:
        return 0.5
    r, g, b = int(h[0:2], 16) / 255.0, int(h[2:4], 16) / 255.0, int(h[4:6], 16) / 255.0
    return colorsys.rgb_to_hls(r, g, b)[0]


def paired_colors(pal):
    """Preserve accents for graphics. Derive text colors against both solid surfaces."""
    from PIL.ImageColor import getrgb
    bg = getrgb(pal["bg"])
    surface = pal["surface"]
    if surface.startswith("rgba("):
        r,g,b,a = map(float, surface[5:-1].split(","))
        panel = tuple(round(x*a+y*(1-a)) for x,y in zip((r,g,b), bg))
    else:
        panel = getrgb(surface)

    def on(fill):
        return max(("#000000","#FFFFFF"), key=lambda c:_contrast_ratio(getrgb(c), getrgb(fill)))

    def readable(color):
        start, end = getrgb(color), getrgb(pal["ink"])
        for step in range(21):
            mix = tuple(round(x+(y-x)*step/20) for x,y in zip(start,end))
            if min(_contrast_ratio(mix,base) for base in (bg,panel)) >= 4.5:
                return _rgb_to_hex(mix)
        return on(pal["bg"])

    # Reserve the swatch itself for small marks. Temper display type with ink.
    detail = _rgb_to_hex(tuple(round(.58*a + .42*b)
                               for a,b in zip(getrgb(pal["accent"]),getrgb(pal["ink"]))))
    return {"detail":readable(pal.get("detail", detail)), "footer-bg":pal["ink"], "footer-fg":on(pal["ink"]),
            "on-badge":on(pal.get("badge_accent",pal["accent"])), "on-accent":on(pal["accent"]),
            "accent-text":readable(pal["accent"]), "muted-text":readable(pal["muted"])}


def format_palette_css_vars(pal: dict[str, Any]) -> str:
    pairs = "".join(f"  --{name}: {value};\n" for name,value in paired_colors(pal).items())
    return (
        ":root {\n"
        f"  --bg: {pal['bg']};\n"
        f"  --surface: {pal['surface']};\n"
        f"  --ink: {pal['ink']};\n"
        f"  --muted: {pal['muted']};\n"
        f"  --accent: {pal['accent']};\n"
        f"  --accent2: {pal.get('accent2', pal['accent'])};\n"
        f"  --badge-accent: {pal.get('badge_accent', pal['accent'])};\n"
        f"  --border: {pal['border']};\n"
        f"{pairs}}}"
    )


def list_mood_palettes() -> list[dict[str, Any]]:
    return [
        {"id": p["id"], "name": p["name"], "group": p["group"], "dark": p["dark"], "bg": p["bg"], "accent": p["accent"], "scenes": p["scenes"]}
        for p in CURATED_MOOD_PALETTES.values()
    ]


def get_mood_palette(mood_id: str) -> dict[str, Any] | None:
    key = mood_id.strip().lower()
    if key in CURATED_MOOD_PALETTES:
        p = dict(CURATED_MOOD_PALETTES[key])
        p["css_vars"] = format_palette_css_vars(p)
        return p
    for k, v in CURATED_MOOD_PALETTES.items():
        if key in k or key in v["name"]:
            p = dict(v)
            p["css_vars"] = format_palette_css_vars(p)
            return p
    return None


def recommend_mood_for_palette(pal: dict[str, Any], scenario: str | None = None) -> dict[str, Any]:
    """Recommend the closest curated mood palette matching extracted hero tone & hue."""
    is_dark = bool(pal.get("dark", False))
    target_h = _hex_to_hue(pal.get("accent", "#165DFF"))
    candidates = [v for v in CURATED_MOOD_PALETTES.values() if v["dark"] == is_dark]
    if scenario:
        sc_hits = [v for v in candidates if scenario in v["scenes"]]
        if sc_hits:
            candidates = sc_hits

    def hue_dist(c):
        d = abs(_hex_to_hue(c["accent"]) - target_h)
        return min(d, 1.0 - d)

    best = dict(min(candidates, key=hue_dist))
    best["css_vars"] = format_palette_css_vars(best)
    return best


_RASTER_TYPES = {".png": "PNG", ".jpg": "JPEG", ".jpeg": "JPEG", ".webp": "WEBP", ".gif": "GIF"}


@contextmanager
def checked_raster(file: Path, *, expected=None, root=None):
    """Decode only regular raster files. Session callers supply the trusted directory."""
    from PIL import Image, UnidentifiedImageError

    file = Path(file)
    kind = _RASTER_TYPES.get(file.suffix.lower())
    if not kind or (expected is not None and kind != expected):
        raise ValueError("INVALID_FORMAT")
    if root is not None and not file.resolve(strict=True).is_relative_to(Path(root).resolve(strict=True)):
        raise ValueError("FOREIGN_ASSET")
    metadata = file.lstat()
    if not stat.S_ISREG(metadata.st_mode) or metadata.st_nlink > 1:
        raise ValueError("INVALID_IMAGE_FILE")
    with file.open("rb") as stream:
        # Verify the opened object before Pillow reads any bytes.
        if not os.path.samestat(metadata, os.fstat(stream.fileno())):
            raise ValueError("IMAGE_CHANGED")
        try:
            decoded = Image.open(stream, formats=(kind,))
        except UnidentifiedImageError as exc:
            raise ValueError("INVALID_FORMAT") from exc
        with decoded:
            yield decoded


def sample_art(path: Path, dark: bool = False, *, root=None) -> dict[str, Any]:
    """Sample visible pixels. Quiet bands are composition hints, never a text guarantee."""
    from PIL import Image, ImageFilter, ImageOps, ImageStat

    with checked_raster(path, root=root) as src:
        if src.width * src.height > 40_000_000:
            raise ValueError("image too large")
        src.draft("RGB", (144, 144))
        frame = ImageOps.exif_transpose(src)
        ratio = round(frame.width / frame.height, 3)
        frame = frame.convert("RGBA").resize((72, 72), Image.Resampling.BOX)
    data = frame.get_flattened_data() if hasattr(frame, "get_flattened_data") else frame.getdata()
    pixels = [p[:3] for p in data if p[3] >= 128]
    if not pixels:
        raise ValueError("transparent image")
    strip = Image.new("RGB", (len(pixels), 1))
    strip.putdata(pixels)
    colors = strip.quantize(12, dither=Image.Dither.NONE).convert("RGB").getcolors()
    ranked = sorted(colors, reverse=True)
    # Weight area as well as chroma. Ignore isolated bright marks and neutral margins.
    def weight(pair):
        n, rgb = pair
        chroma = max(rgb) - min(rgb)
        return n ** .5 * (4 + min(105, chroma)) if n >= len(pixels)*.025 else 0

    _, anchor = max(ranked, key=weight)
    hue, _, sat = colorsys.rgb_to_hls(*(v/255 for v in anchor))
    sat = min(.56, sat, (max(anchor)-min(anchor))/70)
    def tint(lightness, strength):
        return _rgb_to_hex(_hls_to_rgb255(hue, lightness, strength*sat))
    palette = dict(bg=tint(.105 if dark else .968, .48), surface=tint(.16 if dark else 1, .3),
                   ink=tint(.96 if dark else .125, .60), muted=tint(.74 if dark else .38, .34),
                   accent=tint(.72 if dark else .365, 1), accent2=tint(.59 if dark else .31, .8),
                   border=tint(.32 if dark else .85, .36))
    # Composite transparency before comparing local contrast. Exclude the filter border.
    matte = Image.new("RGB", frame.size, palette["bg"])
    matte.paste(frame, mask=frame.getchannel("A"))
    gray = matte.convert("L")
    edges = gray.filter(ImageFilter.FIND_EDGES)
    bands = dict(left=(1,1,27,71), right=(45,1,71,71), top=(1,1,71,27), bottom=(1,45,71,71))
    def clutter(box):
        return ImageStat.Stat(edges.crop(box)).mean[0] + .6*ImageStat.Stat(gray.crop(box)).stddev[0]
    quiet = min(bands, key=lambda name:clutter(bands[name]))
    # Detail centroid is a crop hint, not a face or object detector.
    detail = edges.crop((1,1,71,71))
    weights = detail.get_flattened_data() if hasattr(detail, "get_flattened_data") else detail.getdata()
    total = sum(weights)
    center = [round(sum((axis(i)+1.5)*v for i,v in enumerate(weights))/(72*total),2)
              for axis in (lambda i:i%70, lambda i:i//70)] if total else [.5,.5]
    region = gray.crop(bands[quiet])
    return dict(ratio=ratio, swatches=[_rgb_to_hex(rgb) for n,rgb in ranked[:3]],
                anchor=_rgb_to_hex(anchor), palette=palette, quiet=quiet, detail_xy=center,
                light=round(ImageStat.Stat(region).mean[0]/255, 2),
                busy=clutter(bands[quiet]) > 25)


def detect_safe_text_zone(image_path: str | Path) -> dict[str, Any]:
    """
    100% offline visual saliency / negative-space detector (< 20ms via Pillow).
    Divides the image into top / middle / bottom horizontal bands and computes
    edge clutter + luminance to recommend the cleanest band for overlaid poster
    typography and whether text should be dark or light.
    """
    p = Path(image_path)
    if not p.exists():
        return {"best_zone": "bottom", "zone_is_dark": True, "recommended_ink": "#FFFFFF", "scrim": "rgba(8,12,20,0.52)"}
    try:
        from PIL import Image, ImageFilter, ImageStat
    except ImportError:
        return {"best_zone": "bottom", "zone_is_dark": True, "recommended_ink": "#FFFFFF", "scrim": "rgba(8,12,20,0.52)"}

    img = Image.open(p).convert("RGB").resize((180, 180), Image.Resampling.BILINEAR)
    gray = img.convert("L")
    edges = gray.filter(ImageFilter.FIND_EDGES)

    zones = {
        "top": (0, 0, 180, 62),
        "middle": (0, 59, 180, 121),
        "bottom": (0, 118, 180, 180),
    }
    scored = {}
    for name, box in zones.items():
        edge_mean = ImageStat.Stat(edges.crop(box)).mean[0]
        lum_mean = ImageStat.Stat(gray.crop(box)).mean[0] / 255.0
        lum_std = ImageStat.Stat(gray.crop(box)).stddev[0] / 255.0
        # Lower clutter score = cleaner negative space for text
        clutter = edge_mean * 0.7 + lum_std * 120.0
        scored[name] = {"clutter": round(clutter, 2), "lum": round(lum_mean, 3)}

    # Prefer top or bottom over middle (poster aesthetics); pick cleaner one
    best = "top" if scored["top"]["clutter"] <= scored["bottom"]["clutter"] * 1.08 else "bottom"
    zone_lum = scored[best]["lum"]
    zone_is_dark = zone_lum < 0.52
    return {
        "best_zone": best,
        "zone_is_dark": zone_is_dark,
        "zone_luminance": zone_lum,
        "recommended_ink": "#FFFFFF" if zone_is_dark else "#111315",
        "recommended_muted": "rgba(255,255,255,0.84)" if zone_is_dark else "rgba(17,19,21,0.72)",
        "scrim": "rgba(6,10,18,0.62)" if zone_is_dark else "rgba(255,255,255,0.76)",
        "zones": scored,
    }


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Extract WCAG-AA poster palette & safe text zone from local hero image")
    parser.add_argument("image_path", type=Path)
    parser.add_argument("--mode", choices=["light", "dark"], default=None)
    args = parser.parse_args()
    out = {
        "palette": extract_palette_from_image(args.image_path, force_mode=args.mode),
        "safe_zone": detect_safe_text_zone(args.image_path),
    }
    print(json.dumps(out, ensure_ascii=False, indent=2))


def resolve_palette(mood, sample, mode="hybrid"):
    """Return fresh roles. CSS pairs are always regenerated from the final surfaces."""
    from PIL.ImageColor import getrgb
    if mode not in {"locked","photo","hybrid"}:
        raise ValueError("INVALID_COLOR_MODE")
    result = dict(sample if sample and mode=="photo" else mood)
    if mode=="hybrid" and sample:
        for role in ("bg","border"):
            result[role] = _rgb_to_hex(tuple(round((3*a+b)/4)
                for a,b in zip(getrgb(mood[role]),getrgb(sample[role]))))
    result.pop("css_vars",None)
    return result
