#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Module 2: Deterministic Offline Media Taming & Color Psychology Pipeline (`media_pipeline.py`).
Pure Python stdlib + Pillow (< 120ms, zero external models, zero network):
  1. 13 Curated Mood Palettes (with `surface_muted` secondary grey-muting & alert yellow).
  2. Speaker Portrait Dual-Mode Router:
     - Only pure transparent PNG or ultra-pure uniform white backdrop (>=242 lum, spread<=14) uses `cutout`;
     - All gradient studio, office, or lifestyle portraits auto-route to `arch_frame` (zero jagged hair halo!).
  3. Dual-Source QR Code Handler:
     - URL -> zero-dep vector SVG matched to poster ink color;
     - Screenshot image -> auto-crops outer phone screenshot margins into a clean quiet-zone tray;
     - Empty/None -> returns None (strictly no fake QR!).
  4. Custom User Backdrop Analyzer:
     - 64x64 gradient energy map locates `subject_bbox` & `ideal_text_zone`;
     - Applies Grandmother's Color Clash-Avoidance & Echoing Laws (busy->pure white+veil, mid-grey->champagne gold, clean->hue-borrowed accent + WCAG AA >= 4.6:1).
"""
from __future__ import annotations

import collections
import colorsys
import re
from pathlib import Path
from typing import Any
from urllib.parse import unquote, urlparse

from PIL import Image, ImageFilter

from make_qrcode import generate_qr_svg


# ---------------------------------------------------------------------------
# Color Math & WCAG AA Calibration
# ---------------------------------------------------------------------------

def _srgb_to_lin(c: float) -> float:
    v = c / 255.0
    return v / 12.92 if v <= 0.03928 else ((v + 0.055) / 1.055) ** 2.4


def rel_luminance(rgb: tuple[int, int, int]) -> float:
    return 0.2126 * _srgb_to_lin(rgb[0]) + 0.7152 * _srgb_to_lin(rgb[1]) + 0.0722 * _srgb_to_lin(rgb[2])


def contrast_ratio(rgb1: tuple[int, int, int], rgb2: tuple[int, int, int]) -> float:
    l1, l2 = rel_luminance(rgb1), rel_luminance(rgb2)
    return (max(l1, l2) + 0.05) / (min(l1, l2) + 0.05)


def hex_to_rgb(hex_str: str, default: tuple[int, int, int] = (22, 93, 255)) -> tuple[int, int, int]:
    s = (hex_str or "").strip().lstrip("#")
    if len(s) == 3:
        s = "".join(ch * 2 for ch in s)
    if len(s) != 6:
        return default
    try:
        return (int(s[0:2], 16), int(s[2:4], 16), int(s[4:6], 16))
    except ValueError:
        return default


def rgb_to_hex(rgb: tuple[int, int, int]) -> str:
    return "#{:02X}{:02X}{:02X}".format(
        max(0, min(255, int(rgb[0]))),
        max(0, min(255, int(rgb[1]))),
        max(0, min(255, int(rgb[2]))),
    )


def _hls_to_rgb255(h: float, l: float, s: float) -> tuple[int, int, int]:
    r, g, b = colorsys.hls_to_rgb(h % 1.0, max(0.0, min(1.0, l)), max(0.0, min(1.0, s)))
    return (int(round(r * 255)), int(round(g * 255)), int(round(b * 255)))


# ---------------------------------------------------------------------------
# Curated Designer Mood Palettes (Decoupled from Font Quadrants)
# Includes `surface_muted` for Grandmother's Anti-Averaging Law (次要区压灰半档)
# ---------------------------------------------------------------------------

MOOD_PALETTES: dict[str, dict[str, Any]] = {
    "01_crisp_gallery": {
        "id": "01_crisp_gallery", "name": "极简暖白 · 建筑杂志", "dark": False,
        "bg": "#F6F2E9", "surface": "#FFFFFF", "surface_muted": "#ECE7DC",
        "ink": "#122033", "muted": "#4A5C73", "accent": "#C2412D", "accent2": "#9E3120",
        "badge_accent": "#D64933", "border": "#D8D2C5",
    },
    "02_glacier_blue": {
        "id": "02_glacier_blue", "name": "晴空冰蓝 · 科技研发", "dark": False,
        "bg": "#F2F7FE", "surface": "#FFFFFF", "surface_muted": "#E6EEF8",
        "ink": "#0D1B33", "muted": "#4B6080", "accent": "#165DFF", "accent2": "#0E42B8",
        "badge_accent": "#256BFF", "border": "#CFDDF3",
    },
    "03_fresh_mint": {
        "id": "03_fresh_mint", "name": "清透薄荷 · 软件活水", "dark": False,
        "bg": "#EFF5F4", "surface": "#FFFFFF", "surface_muted": "#E1ECEA",
        "ink": "#0E221E", "muted": "#3E5953", "accent": "#0E8A6D", "accent2": "#0A6650",
        "badge_accent": "#12A17F", "border": "#CBE0DC",
    },
    "04_vivid_festive": {
        "id": "04_vivid_festive", "name": "缤纷游园 · 活力嘉年华", "dark": False,
        "bg": "#FFF8EE", "surface": "#FFFFFF", "surface_muted": "#FCEEE2",
        "ink": "#1F1215", "muted": "#5C3A41", "accent": "#D92638", "accent2": "#009990",
        "badge_accent": "#FF5A36", "border": "#F2D5CE",
    },
    "05_trust_cobalt": {
        "id": "05_trust_cobalt", "name": "静谧钴蓝 · 廉洁法度", "dark": False,
        "bg": "#F3F6FC", "surface": "#FFFFFF", "surface_muted": "#E5ECF8",
        "ink": "#0F1D38", "muted": "#3E5275", "accent": "#1D4ED8", "accent2": "#163B9E",
        "badge_accent": "#2B5CE6", "border": "#CAD6ED",
    },
    "06_autumn_meadow": {
        "id": "06_autumn_meadow", "name": "暖金松林 · 山野户外", "dark": False,
        "bg": "#FDF7E7", "surface": "#FFFFFF", "surface_muted": "#F3EAD2",
        "ink": "#163325", "muted": "#3D5448", "accent": "#C96A12", "accent2": "#1E6B58",
        "badge_accent": "#D97706", "border": "#E5DAC0",
    },
    "07_arch_silver": {
        "id": "07_arch_silver", "name": "冷银书刊 · 严谨内招", "dark": False,
        "bg": "#F3F6FA", "surface": "#FFFFFF", "surface_muted": "#E8EEF5",
        "ink": "#0F172A", "muted": "#475569", "accent": "#1D4ED8", "accent2": "#1E3A8A",
        "badge_accent": "#2563EB", "border": "#CBD5E1",
    },
    "08_warm_terracotta": {
        "id": "08_warm_terracotta", "name": "暖米陶土 · 讲堂茶话", "dark": False,
        "bg": "#FAF6F0", "surface": "#FFFFFF", "surface_muted": "#ECE4D8",
        "ink": "#1F1916", "muted": "#54463E", "accent": "#C24D2C", "accent2": "#9A391E",
        "badge_accent": "#D15230", "border": "#DFD5C7",
    },
    "09_oriental_celadon": {
        "id": "09_oriental_celadon", "name": "宣纸青黛 · 荣誉礼仪", "dark": False,
        "bg": "#F6F3EA", "surface": "#FFFFFF", "surface_muted": "#EAE6DA",
        "ink": "#14221E", "muted": "#2F4841", "accent": "#1E6B58", "accent2": "#B8332A",
        "badge_accent": "#246A58", "border": "#D6DDD7",
    },
    "10_obsidian_gold": {
        "id": "10_obsidian_gold", "name": "曜石鎏金 · 尊享晚宴", "dark": True,
        "bg": "#0D0C0A", "surface": "#1B1916", "surface_muted": "#151310",
        "ink": "#F5EFE6", "muted": "#C8BCA8", "accent": "#ECC87E", "accent2": "#C99A49",
        "badge_accent": "#E5C384", "border": "#3A3327", "headline_ink": "#ECC87E",
    },
    "11_aurora_cyan": {
        "id": "11_aurora_cyan", "name": "深海极光 · 智算峰会", "dark": True,
        "bg": "#08101E", "surface": "#131F35", "surface_muted": "#0E182B",
        "ink": "#F8FAFC", "muted": "#94A3B8", "accent": "#22D3EE", "accent2": "#0EA5E9",
        "badge_accent": "#38BDF8", "border": "#223552", "headline_ink": "#FFFFFF",
    },
    "12_royal_crimson": {
        "id": "12_royal_crimson", "name": "绯红流金 · 里程碑喜报", "dark": True,
        "bg": "#22070C", "surface": "#380F17", "surface_muted": "#2C0B11",
        "ink": "#FFF7ED", "muted": "#EABFB0", "accent": "#F6C453", "accent2": "#D99826",
        "badge_accent": "#F5B942", "border": "#5E232B", "headline_ink": "#FFFFFF",
    },
    "13_amber_alert": {
        "id": "13_amber_alert", "name": "工业深蓝 · 琥珀高警示", "dark": True,
        "bg": "#0C1422", "surface": "#131F33", "surface_muted": "#0F1A2C",
        "ink": "#FFFFFF", "muted": "#CBD5E1", "accent": "#FFB800", "accent2": "#F59E0B",
        "badge_accent": "#FFB800", "border": "#263650", "headline_ink": "#FFFFFF",
    },
    "14_festive_vermilion": {
        "id": "14_festive_vermilion", "name": "宣纸朱砂 · 节庆华诞", "dark": False,
        "bg": "#FAF3E8", "surface": "#FFFFFF", "surface_muted": "#F0E4D2",
        "ink": "#261310", "muted": "#63423B", "accent": "#B82923", "accent2": "#9E6B1E",
        "badge_accent": "#C9322B", "border": "#E4D2BE",
    },
}


def get_mood_palette(mood_id: str | None) -> dict[str, Any]:
    if not mood_id:
        return dict(MOOD_PALETTES["02_glacier_blue"])
    key = mood_id.strip().lower()
    if key in MOOD_PALETTES:
        return dict(MOOD_PALETTES[key])
    for k, v in MOOD_PALETTES.items():
        if key in k or key in v["name"]:
            return dict(v)
    return dict(MOOD_PALETTES["02_glacier_blue"])


def list_mood_palettes() -> list[dict[str, Any]]:
    return [dict(v) for v in MOOD_PALETTES.values()]


# ---------------------------------------------------------------------------
# Path Resolution Helper
# ---------------------------------------------------------------------------

def _resolve_local_file(raw: str | Path) -> Path | None:
    s = str(raw or "").strip()
    if not s:
        return None
    if s.startswith("file:///") or s.startswith("file://"):
        parsed = urlparse(s)
        p_str = unquote(parsed.path)
        if len(p_str) >= 3 and p_str[0] == "/" and p_str[2] == ":":
            p_str = p_str[1:]
        p = Path(p_str)
    else:
        p = Path(s)
    return p.resolve() if p.exists() and p.is_file() else None


# ---------------------------------------------------------------------------
# 1. Dual-Mode Speaker Portrait Router (Zero Jagged Hair Cutout!)
# ---------------------------------------------------------------------------

def prepare_portrait(src_ref: str | Path, out_dir: str | Path) -> dict[str, Any]:
    """
    Inspect a speaker/guest photo and route cleanly:
    - `cutout`: ONLY when image already has transparent background OR all 4 outer edges are
                ultra-pure uniform studio white (lum >= 242, corner_spread <= 14).
    - `arch_frame`: Default safe & editorial mode for gradient studio backdrops, office shots,
                    and real employee photos (eliminates jagged black-hair halos completely!).
    """
    fp = _resolve_local_file(src_ref)
    if not fp:
        raise FileNotFoundError(f"Speaker portrait file not found: {src_ref}")

    dst_dir = Path(out_dir).resolve()
    dst_dir.mkdir(parents=True, exist_ok=True)

    with Image.open(fp) as im:
        rgba = im.convert("RGBA")
        w0, h0 = rgba.size
        if max(w0, h0) > 1000:
            rgba.thumbnail((1000, 1000), Image.Resampling.LANCZOS)
        w, h = rgba.size
        px = rgba.load()

        # Check if PNG already has clean alpha transparency on corners
        corner_coords = [(2, 2), (w - 3, 2), (2, min(h - 3, h // 3)), (w - 3, min(h - 3, h // 3))]
        corner_alphas = [px[x, y][3] for x, y in corner_coords]
        if min(corner_alphas) < 35 and sum(1 for a in corner_alphas if a < 35) >= 3:
            dst = dst_dir / f"portrait_{fp.stem}_alpha.png"
            rgba.save(dst, format="PNG", optimize=True)
            return {
                "mode": "cutout",
                "uri": dst.as_uri(),
                "file": str(dst),
                "width": w,
                "height": h,
                "reason": "existing_alpha_channel",
            }

        # Check border purity for solid-white studio ID photo
        samples = [
            px[4, 4][:3],
            px[w - 5, 4][:3],
            px[w // 2, 3][:3],
            px[4, h // 3][:3],
            px[w - 5, h // 3][:3],
        ]
        spread = max(
            abs(a[0] - b[0]) + abs(a[1] - b[1]) + abs(a[2] - b[2])
            for a in samples for b in samples
        )
        avg_rgb = tuple(int(round(sum(c[i] for c in samples) / len(samples))) for i in range(3))
        avg_lum = sum(avg_rgb) / 3.0

        if avg_lum >= 242.0 and spread <= 14:
            # Pure white studio backdrop -> safe connected flood-fill + largest foreground component
            visited = [[False] * w for _ in range(h)]
            bg_mask = [[False] * w for _ in range(h)]
            q = collections.deque()
            for xx in range(w):
                q.append((xx, 0))
            for yy in range(h):
                q.append((0, yy))
                q.append((w - 1, yy))

            removed = 0
            while q:
                cx, cy = q.popleft()
                if cx < 0 or cx >= w or cy < 0 or cy >= h or visited[cy][cx]:
                    continue
                visited[cy][cx] = True
                r, g, b = px[cx, cy][:3]
                if abs(r - avg_rgb[0]) + abs(g - avg_rgb[1]) + abs(b - avg_rgb[2]) <= 26:
                    bg_mask[cy][cx] = True
                    removed += 1
                    q.append((cx + 1, cy))
                    q.append((cx - 1, cy))
                    q.append((cx, cy + 1))
                    q.append((cx, cy - 1))

            ratio = removed / max(1, w * h)
            if 0.10 <= ratio <= 0.78:
                alpha = Image.new("L", (w, h), 255)
                apx = alpha.load()
                for yy in range(h):
                    for xx in range(w):
                        if bg_mask[yy][xx]:
                            apx[xx, yy] = 0
                alpha = alpha.filter(ImageFilter.MinFilter(3)).filter(ImageFilter.GaussianBlur(1.2))
                rgba.putalpha(alpha)
                dst = dst_dir / f"portrait_{fp.stem}_cutout.png"
                rgba.save(dst, format="PNG", optimize=True)
                return {
                    "mode": "cutout",
                    "uri": dst.as_uri(),
                    "file": str(dst),
                    "width": w,
                    "height": h,
                    "reason": "pure_white_studio_backdrop",
                }

        # Default Safe & Magazine-Grade Mode: Sculpted Architectural Arch Frame!
        # Estimate vertical head framing (square photos keep center 18%, tall portraits center 14%)
        obj_pos = "center 18%" if (w / max(1, h)) >= 0.88 else "center 14%"
        return {
            "mode": "arch_frame",
            "uri": fp.as_uri(),
            "file": str(fp),
            "width": w0,
            "height": h0,
            "object_position": obj_pos,
            "reason": "natural_backdrop_preserved_in_arch",
        }


# ---------------------------------------------------------------------------
# 2. Dual-Source QR Code Handler (Vector URL or Auto-Trimmed Screenshot)
# ---------------------------------------------------------------------------

def prepare_qrcode(
    qr_source: str | None,
    out_dir: str | Path,
    fg: str = "#0F1E36",
    bg: str = "#FFFFFF",
) -> dict[str, Any] | None:
    """
    - None / "" -> None (strictly no fake QR!).
    - Local image file -> auto-crops excess mobile screenshot margins around the dark QR matrix.
    - URL / text string -> generates crisp offline vector SVG QR code matched to `fg`.
    """
    raw = str(qr_source or "").strip()
    if not raw or raw.lower() in ("none", "null", "false"):
        return None

    fp = _resolve_local_file(raw)
    if fp:
        dst_dir = Path(out_dir).resolve()
        dst_dir.mkdir(parents=True, exist_ok=True)
        with Image.open(fp) as im:
            rgb = im.convert("RGB")
            w, h = rgb.size
            gray = rgb.convert("L")
            # Locate dark QR modules (luminance < 110) inside central 92% to trim phone status bars
            gpx = gray.load()
            mx0, my0 = int(w * 0.04), int(h * 0.04)
            mx1, my1 = int(w * 0.96), int(h * 0.96)
            xs, ys = [], []
            for yy in range(my0, my1, max(1, h // 240)):
                for xx in range(mx0, mx1, max(1, w // 240)):
                    if gpx[xx, yy] < 110:
                        xs.append(xx)
                        ys.append(yy)
            if len(xs) >= 20:
                pad = max(12, int(min(w, h) * 0.04))
                cx0 = max(0, min(xs) - pad)
                cy0 = max(0, min(ys) - pad)
                cx1 = min(w, max(xs) + pad)
                cy1 = min(h, max(ys) + pad)
                # Only crop if result is roughly square-ish QR region
                cw, ch = cx1 - cx0, cy1 - cy0
                if 0.65 <= (cw / max(1, ch)) <= 1.55 and cw >= 64:
                    rgb = rgb.crop((cx0, cy0, cx1, cy1))

            rgb.thumbnail((480, 480), Image.Resampling.LANCZOS)
            dst = dst_dir / f"qr_{fp.stem}_clean.png"
            rgb.save(dst, format="PNG", optimize=True)
            return {"kind": "img", "uri": dst.as_uri(), "file": str(dst)}

    # Guardrail: never encode a missing local image/file path as literal QR text (e.g. "missing_signup.png")!
    is_url_scheme = bool(re.match(r"^[a-zA-Z][a-zA-Z0-9+.-]{1,15}://", raw)) and not raw.lower().startswith("file://")
    looks_like_filepath = (
        raw.lower().startswith("file://")
        or bool(re.match(r"^(?:[a-zA-Z]:[\\/]|\\\\|\.{1,2}[\\/]|~[\\/]|/)", raw))
        or (not is_url_scheme and bool(re.search(r"\.(?:png|jpe?g|webp|gif|bmp|svg|tiff?|pdf|ico)$", raw, flags=re.I)))
    )
    if looks_like_filepath:
        raise FileNotFoundError(f"QR code image file not found: {raw}")

    # Otherwise generate zero-dependency vector SVG QR
    svg_str = generate_qr_svg(raw, fg=fg, bg=bg, border=1)
    return {"kind": "svg", "svg": svg_str, "url": raw}


# ---------------------------------------------------------------------------
# 3. Custom User Backdrop Taming (Subject BBox + Color Clash/Echo Laws)
# ---------------------------------------------------------------------------

def analyze_custom_backdrop(src_ref: str | Path, force_dark: bool | None = None) -> dict[str, Any]:
    """
    Analyze any user-uploaded backdrop image (<35ms):
    1. Locates `subject_bbox` & `edge_extend_bg` so `compile_poster.py` avoids slicing people or poking headlines.
    2. Applies Grandmother's Color Laws:
       - Busy multi-color ground -> pure white/deep ink headline + localized reading veil;
       - Mid-dark grey ground -> Champagne Gold (#ECC87E) headline to escape black/white sink;
       - Clean ground -> borrows expressive chromatic accent (WCAG AA >= 4.6:1) + half-step muted secondary surface.
    """
    fp = _resolve_local_file(src_ref)
    if not fp:
        raise FileNotFoundError(f"Custom backdrop not found: {src_ref}")

    with Image.open(fp) as im:
        rgb = im.convert("RGB")
        w, h = rgb.size
        small = rgb.resize((64, 64), Image.Resampling.BILINEAR)
        px = small.load()
        all_pixels = [px[x, y] for y in range(64) for x in range(64)]

        top_strip = [px[x, y] for y in range(4) for x in range(6, 58)]
        top_rgb = tuple(int(round(sum(c[i] for c in top_strip) / len(top_strip))) for i in range(3))
        bot_strip = [px[x, y] for y in range(60, 64) for x in range(6, 58)]
        bot_rgb = tuple(int(round(sum(c[i] for c in bot_strip) / len(bot_strip))) for i in range(3))

        # Saliency / gradient energy map
        edges = small.convert("L").filter(ImageFilter.FIND_EDGES)
        epx = edges.load()
        evals = [epx[x, y] for y in range(2, 62) for x in range(2, 62)]
        mean_edge = sum(evals) / max(1, len(evals))
        evals_sorted = sorted(evals)
        thresh = max(28, evals_sorted[int(len(evals_sorted) * 0.78)])

        xs, ys = [], []
        for y in range(3, 61):
            for x in range(3, 61):
                if epx[x, y] >= thresh:
                    xs.append(x / 64.0)
                    ys.append(y / 64.0)
        if len(xs) >= 12:
            xs.sort()
            ys.sort()
            bbox = [
                round(xs[int(len(xs) * 0.08)], 3),
                round(ys[int(len(ys) * 0.08)], 3),
                round(xs[int(len(xs) * 0.92)], 3),
                round(ys[int(len(ys) * 0.92)], 3),
            ]
        else:
            bbox = [0.15, 0.22, 0.85, 0.85]

        top_energy = sum(epx[x, y] for y in range(2, 24) for x in range(4, 60)) / (22 * 56)
        left_energy = sum(epx[x, y] for y in range(4, 60) for x in range(2, 26)) / (56 * 24)
        ideal_zone = "top" if top_energy <= left_energy * 1.1 else "left"

        avg_lum = sum(rel_luminance(p) for p in all_pixels) / len(all_pixels)
        q = small.quantize(colors=8, method=Image.Quantize.MEDIANCUT)
        qpal = q.getpalette() or []
        counts = sorted(q.getcolors() or [], reverse=True)
        cands = []
        for cnt, idx in counts:
            crgb = (qpal[idx * 3], qpal[idx * 3 + 1], qpal[idx * 3 + 2])
            hh, ll, ss = colorsys.rgb_to_hls(crgb[0] / 255.0, crgb[1] / 255.0, crgb[2] / 255.0)
            cands.append({"rgb": crgb, "cnt": cnt, "h": hh, "l": ll, "s": ss})

        dom = cands[0] if cands else {"rgb": (240, 244, 248), "cnt": 1, "h": 0.6, "l": 0.95, "s": 0.1}
        chrom = [c for c in cands if c["s"] >= 0.18 and 0.14 <= c["l"] <= 0.82]
        max_sat = max((c["s"] for c in cands), default=0.0)

        # Law 2: Mid-dark grey monochrome clash (sRGB ~45..165 -> linear lum 0.025..0.38) -> Champagne Gold headline pop!
        is_mid_grey = (0.025 <= avg_lum <= 0.38) and (max_sat < 0.20) and (force_dark is not False)
        is_dark = bool(force_dark) if force_dark is not None else (avg_lum < 0.26 or is_mid_grey)
        is_busy = mean_edge > 34.0

        if is_mid_grey:
            palette = dict(MOOD_PALETTES["10_obsidian_gold"])
            color_strategy = "mid_grey_escape_gold"
        elif is_dark:
            acc_h = chrom[0]["h"] if chrom else dom["h"]
            acc_s = max(0.52, min(0.80, chrom[0]["s"] * 1.1)) if chrom else 0.58
            bg_rgb = _hls_to_rgb255(dom["h"], 0.08, min(0.30, max(0.10, dom["s"] * 0.55)))
            surf_rgb = _hls_to_rgb255(dom["h"], 0.14, min(0.26, max(0.10, dom["s"] * 0.50)))
            muted_surf = _hls_to_rgb255(dom["h"], 0.11, min(0.26, max(0.10, dom["s"] * 0.50)))
            acc_l = 0.66
            acc_rgb = _hls_to_rgb255(acc_h, acc_l, acc_s)
            while acc_l < 0.84 and contrast_ratio(acc_rgb, bg_rgb) < 4.8:
                acc_l += 0.03
                acc_rgb = _hls_to_rgb255(acc_h, acc_l, acc_s)
            palette = {
                "id": "custom_dark", "name": "底图自动吸色(深色)", "dark": True,
                "bg": rgb_to_hex(bg_rgb), "surface": rgb_to_hex(surf_rgb),
                "surface_muted": rgb_to_hex(muted_surf),
                "ink": "#FFFFFF", "muted": "#CBD5E1",
                "accent": rgb_to_hex(acc_rgb), "accent2": rgb_to_hex(acc_rgb),
                "badge_accent": rgb_to_hex(acc_rgb),
                "border": "rgba(255,255,255,0.20)",
                "headline_ink": "#FFFFFF",
            }
            color_strategy = "busy_pure_white" if is_busy else "dark_echo_accent"
        else:
            acc_h = chrom[0]["h"] if chrom else (dom["h"] if dom["s"] > 0.05 else 0.58)
            acc_s = max(0.48, min(0.78, chrom[0]["s"] * 1.15)) if chrom else 0.45
            if 0.10 <= acc_h <= 0.22:
                acc_h = 0.045 if acc_h < 0.165 else 0.42
            bg_s = min(0.20, max(0.06, dom["s"] * 0.50))
            bg_rgb = _hls_to_rgb255(dom["h"], 0.96, bg_s)
            muted_surf = _hls_to_rgb255(dom["h"], 0.915, min(0.22, bg_s * 1.05))
            ink_rgb = _hls_to_rgb255(acc_h, 0.11, min(0.18, acc_s * 0.35))
            muted_rgb = _hls_to_rgb255(acc_h, 0.34, min(0.16, acc_s * 0.30))
            border_rgb = _hls_to_rgb255(dom["h"], 0.84, min(0.22, bg_s * 1.1))
            acc_l = 0.42
            acc_rgb = _hls_to_rgb255(acc_h, acc_l, acc_s)
            while acc_l > 0.18 and (contrast_ratio(acc_rgb, bg_rgb) < 4.6 or contrast_ratio(acc_rgb, (255, 255, 255)) < 4.6):
                acc_l -= 0.025
                acc_rgb = _hls_to_rgb255(acc_h, acc_l, acc_s)
            palette = {
                "id": "custom_light", "name": "底图自动吸色(浅色)", "dark": False,
                "bg": rgb_to_hex(bg_rgb), "surface": "#FFFFFF",
                "surface_muted": rgb_to_hex(muted_surf),
                "ink": rgb_to_hex(ink_rgb), "muted": rgb_to_hex(muted_rgb),
                "accent": rgb_to_hex(acc_rgb), "accent2": rgb_to_hex(acc_rgb),
                "badge_accent": rgb_to_hex(_hls_to_rgb255(acc_h, min(0.50, acc_l + 0.06), max(0.62, acc_s))),
                "border": rgb_to_hex(border_rgb),
                "headline_ink": rgb_to_hex(ink_rgb),
            }
            color_strategy = "light_busy_veil" if is_busy else "light_borrowed_echo"

        return {
            "uri": fp.as_uri(),
            "file": str(fp),
            "is_custom": True,
            "natural_size": [w, h],
            "subject_bbox": bbox,
            "must_keep_bbox": bbox if (w / max(1, h)) >= 1.25 else None,
            "ideal_text_zone": ideal_zone,
            "edge_extend_bg": rgb_to_hex(top_rgb),
            "bottom_extend_bg": rgb_to_hex(bot_rgb),
            "is_busy": is_busy,
            "color_strategy": color_strategy,
            "palette": palette,
        }


# ---------------------------------------------------------------------------
# 4. Prize Pedestal & Optional AI Watermark Cleaner
# ---------------------------------------------------------------------------

def prepare_prize_image(
    src_ref: str | Path,
    out_dir: str | Path,
    size: int = 560,
    strip_watermark: bool = False,
) -> dict[str, Any]:
    fp = _resolve_local_file(src_ref)
    if not fp:
        raise FileNotFoundError(f"Prize image not found: {src_ref}")
    dst_dir = Path(out_dir).resolve()
    dst_dir.mkdir(parents=True, exist_ok=True)

    with Image.open(fp) as im:
        rgba = im.convert("RGBA")
        if strip_watermark:
            cw, ch = rgba.size
            rgba = rgba.crop((0, 0, cw, int(ch * 0.92)))
        inner = int(size * 0.92)
        rgba.thumbnail((inner, inner), Image.Resampling.LANCZOS)
        tray = Image.new("RGBA", (size, size), (255, 255, 255, 255))
        ox = (size - rgba.width) // 2
        oy = (size - rgba.height) // 2
        tray.paste(rgba, (ox, oy), rgba)
        dst = dst_dir / f"prize_{fp.stem}_clean.jpg"
        tray.convert("RGB").save(dst, format="JPEG", quality=92, optimize=True)
        return {"uri": dst.as_uri(), "file": str(dst), "size": size}
