#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Module 4: Artist-Rule Declarative Poster Compiler (`compile_poster.py`).
Compiles a compact ~35-line `poster_spec.json` into clean, readable, 100% offline self-contained HTML/CSS (< 60ms):
  - 6 Standard Aspect Ratios (`9:16`, `3:4`, `1:1`, `4:3`, `16:9`, `2.35:1`) + `auto-long`
    with automatic vertical-to-horizontal coordinate translation for `4:3`, `16:9`, and `2.35:1`.
  - 4 Master Spatial Skeletons (`S1_full_focal`, `S2_asymmetric_2_1`, `S3_editorial_siderail`, `S4_spine_cascade`)
    strictly enforcing the "One-Break Rule" (单一破序原则) & secondary-zone grey muting (反平均用力).
  - 5 Font Mood Quadrants (`T1`..`T5`) decoupled from 13 Color Mood Palettes (`T1`..`T4` enforce 3-tier heterogeneous fonts).
  - `smart_frame_hero`: Subject-BBox collision avoidance (auto-lowers prisms/books away from headlines; frames full hiking figures without edge-slicing).
  - 7 High-Craft Component Blocks + Dual-Mode Speaker Arch/Cutout + Dual-Source QR/Colophon Dock.
"""
from __future__ import annotations

import html as html_lib
import json
from pathlib import Path
from typing import Any

from brand_vi import get_brand_palette, render_brand_mark_html
from catalog_search import get_hero_entry
from font_loader import get_local_font_css
from media_pipeline import (
    analyze_custom_backdrop,
    contrast_ratio,
    get_mood_palette,
    hex_to_rgb,
    prepare_portrait,
    prepare_prize_image,
    prepare_qrcode,
)
from procedural_art import get_tactile_grain_css, render_chart_svg

ASPECT_DIMS: dict[str, tuple[int, int]] = {
    "9:16": (1080, 1920),
    "3:4": (1080, 1440),
    "1:1": (1080, 1080),
    "4:3": (1440, 1080),
    "16:9": (1920, 1080),
    "2.35:1": (1800, 766),
}

# 5 Font Mood Quadrants (Decoupled from Color Moods!)
FONT_PACKS: dict[str, dict[str, Any]] = {
    "T1_sculptural_serif": {
        "h1_font": "var(--font-serif)", "h1_weight": "900",
        "sub_font": "var(--font-kai)", "sub_weight": "700",
        "body_font": "var(--font-sans)", "org_font": "var(--font-serif)",
        "h1_base": 84, "letter_spacing": "0.01em",
    },
    "T2_oriental_ceremony": {
        "h1_font": "var(--font-art-serif)", "h1_weight": "700",
        "sub_font": "var(--font-kai)", "sub_weight": "600",
        "body_font": "var(--font-sans)", "org_font": "var(--font-sans)",
        "h1_base": 92, "letter_spacing": "0.04em",
    },
    "T3_kinetic_tech": {
        "h1_font": "var(--font-display)", "h1_weight": "800",
        "sub_font": "var(--font-kai)", "sub_weight": "700",
        "body_font": "var(--font-sans)", "org_font": "var(--font-sans)",
        "h1_base": 92, "letter_spacing": "0.015em",
    },
    "T4_playful_lively": {
        "h1_font": "var(--font-playful)", "h1_weight": "400",
        "sub_font": "var(--font-kai)", "sub_weight": "700",
        "body_font": "var(--font-sans)", "org_font": "var(--font-sans)",
        "h1_base": 100, "letter_spacing": "0.02em",
    },
    "T5_strict_authority": {
        "h1_font": "var(--font-sans)", "h1_weight": "900",
        "sub_font": "var(--font-sans)", "sub_weight": "600",
        "body_font": "var(--font-sans)", "org_font": "var(--font-sans)",
        "h1_base": 90, "letter_spacing": "-0.01em",
    },
}


def _esc(val: Any) -> str:
    return html_lib.escape(str(val or ""), quote=True)


def _normalize_lines(headline: str | list[str]) -> list[str]:
    if isinstance(headline, list):
        return [str(x).strip() for x in headline if str(x).strip()]
    raw = str(headline or "").strip()
    if not raw:
        return ["核心主题待补充"]
    for sep in ("\n", "<br>", "<br/>", "｜", "|"):
        if sep in raw:
            return [p.strip() for p in raw.split(sep) if p.strip()]
    return [raw]


def _calc_headline_px(lines: list[str], base_px: int, max_width_px: int, aspect: str, style: str, scale: float = 1.0) -> int:
    max_chars = max((len(ln) for ln in lines), default=6)
    sc = max(0.75, min(1.30, float(scale or 1.0)))
    scaled_base = int(round(base_px * sc))
    if style == "bouncy_wave":
        fit_cap = int(max_width_px / max(5.2, max_chars + 0.45))
        px = min(138, int(round(fit_cap * min(1.08, sc))))
    else:
        fit_px = int((max_width_px - 16) / max(4.8, max_chars + 0.25))
        px = min(scaled_base, int(round(fit_px * min(1.06, max(1.0, sc)))))
    if aspect in ("1:1", "2.35:1"):
        px = min(px, int((78 if aspect == "1:1" else 74) * min(1.12, sc)))
    elif aspect in ("4:3", "16:9"):
        px = min(px, int(84 * min(1.12, sc)))
    return max(62, px)


def _render_headline_html(
    lines: list[str],
    style: str,
    h1_px: int,
    h1_color: str,
    accent: str,
    accent2: str,
) -> str:
    if style == "bouncy_wave":
        full = "".join(lines)
        tilts = [(-5.5, 4, accent), (4.0, -14, h1_color), (-3.5, 8, h1_color), (5.0, -12, accent2), (-4.5, 9, h1_color), (3.5, -10, h1_color), (5.5, 6, accent)]
        spans = []
        for idx, ch in enumerate(full):
            rot, dy, col = tilts[idx % len(tilts)]
            sz = h1_px + (8 if idx % 2 == 0 else -6)
            spans.append(
                f'<span style="display:inline-block;transform:translateY({dy}px) rotate({rot}deg);'
                f'font-size:{sz}px;color:{col};">{_esc(ch)}</span>'
            )
        return (
            f'<h1 class="main-title bouncy" style="font-size:{h1_px}px;display:flex;align-items:baseline;'
            f'flex-wrap:nowrap;gap:5px;text-shadow:0 4px 0 #FFFDF7,0 10px 22px rgba(0,0,0,0.10);">'
            f'{"".join(spans)}</h1>'
        )

    if style == "micro_stagger" and len(lines) >= 2:
        l1 = _esc(lines[0])
        rest = "<br>".join(_esc(x) for x in lines[1:])
        return (
            f'<h1 class="main-title" style="font-size:{h1_px}px;color:{h1_color};">'
            f'<span class="autofit-1line" style="display:block;white-space:nowrap;">{l1}</span>'
            f'<span class="autofit-1line" style="display:block;white-space:nowrap;padding-left:60px;position:relative;">'
            f'<i style="position:absolute;left:0;top:52%;width:44px;height:6px;background:{accent};border-radius:3px;display:block;"></i>'
            f'{rest}</span></h1>'
        )

    joined = "".join(f'<span class="autofit-1line" style="display:block;white-space:nowrap;">{_esc(ln)}</span>' for ln in lines)
    return f'<h1 class="main-title" style="font-size:{h1_px}px;color:{h1_color};">{joined}</h1>'


def _infer_hero_mood_and_font(hero_meta: dict[str, Any] | None) -> tuple[str, str | None]:
    """
    Harmonize mood palette & font quadrant with hero artwork when user/LLM omits `canvas.mood` or `canvas.font_pack`.
    Prevents warm Chinese festivals (Spring Festival, Mid-Autumn, Dragon Boat, National Day) from falling back to
    cold tech-blue `02_glacier_blue` (#165DFF) or oblique tech font `T3_kinetic_tech`.
    """
    if not hero_meta:
        return "02_glacier_blue", None
    occ = str(hero_meta.get("occasion") or "").strip()
    tone = str(hero_meta.get("tone") or "light").strip().lower()
    carrier = str(hero_meta.get("carrier") or "").strip().lower()
    scenes = hero_meta.get("scenes") or []
    ext_rgb = hex_to_rgb(hero_meta.get("edge_extend_bg") or "", (242, 246, 252))
    r, g, b = ext_rgb

    # 1. Infer harmonious Mood Palette
    if tone == "dark":
        if occ in ("春节", "国庆节", "中国品牌日") or (r > b + 35 and r > g + 22):
            mood_id = "12_royal_crimson"
        elif occ in ("1024程序员节",) or (b > r + 32 and ("03_event_agenda" in scenes or "11_engineering_and_brand" in scenes)):
            mood_id = "11_aurora_cyan"
        else:
            mood_id = "10_obsidian_gold"
    else:
        if occ in ("春节", "国庆节", "元宵节", "中国品牌日"):
            mood_id = "14_festive_vermilion"
        elif occ == "端午节":
            mood_id = "09_oriental_celadon"
        elif occ in ("中秋节", "五一劳动节", "元旦", "三八国际妇女节"):
            mood_id = "08_warm_terracotta"
        elif carrier == "oriental_washi" or "04_invitation" in scenes:
            mood_id = "09_oriental_celadon" if (g >= r - 6) else "08_warm_terracotta"
        elif carrier == "native_line_art":
            if "02_internal_recruitment" in scenes and "01_external_recruitment" not in scenes and "07_security_compliance" not in scenes:
                mood_id = "03_fresh_mint"
            elif "07_security_compliance" in scenes:
                mood_id = "05_trust_cobalt"
            else:
                mood_id = "01_crisp_gallery"
        elif "08_event_recruitment" in scenes:
            mood_id = "06_autumn_meadow" if (r - b >= 16) else "04_vivid_festive"
        elif "07_security_compliance" in scenes:
            mood_id = "05_trust_cobalt"
        elif "02_internal_recruitment" in scenes:
            mood_id = "03_fresh_mint"
        else:
            mood_id = "08_warm_terracotta" if (r - b >= 22) else "02_glacier_blue"

    # 2. Infer harmonious Font Pack when omitted
    fpack_hint = None
    if occ in ("春节", "元宵节", "端午节", "中秋节", "国庆节", "中国品牌日") or carrier == "oriental_washi":
        fpack_hint = "T2_oriental_ceremony"
    elif occ in ("五一劳动节", "元旦", "三八国际妇女节", "工程师文化节") or carrier == "native_line_art":
        fpack_hint = "T1_sculptural_serif"
    elif occ == "1024程序员节":
        fpack_hint = "T3_kinetic_tech"

    return mood_id, fpack_hint


def _focal_frame(hero, width, height, ox, oy):
    """Transform both the protected subject and its copy space into canvas pixels."""
    w, h = hero["natural_size"]
    keep, text = hero["must_keep_bbox"], hero["text_bbox"]
    left, top = min(keep[0], text[0]), min(keep[1], text[1])
    right, bottom = max(keep[2], text[2]), max(keep[3], text[3])
    scale = min(max(width / w, height / h), width / (w * (right - left)), height / (h * (bottom - top)))
    rw, rh = w * scale, h * scale

    def offset(size, rendered, lo, hi):
        if size >= rendered:
            return (size - rendered) / 2
        return max(-rendered * lo, min((size - rendered) / 2, size - rendered * hi))

    # Cross-aspect horizontal scroll docking: when a vertical artwork sits on a much wider landscape canvas,
    # dock it to its subject-heavy side and open the opposite matching paper/sky expanse for clean copy!
    if width - rw >= 160:
        keep_cx = (keep[0] + keep[2]) * 0.5
        y = offset(height, rh, top, bottom) + oy
        pad_side = 64 if height <= 800 else 80
        if keep_cx >= 0.45:
            x = (width - rw) + ox
            subj_left = x + keep[0] * rw
            if subj_left - pad_side >= 320:
                region = (float(pad_side), height * 0.14, max(280.0, subj_left - pad_side - 36.0), height * 0.70)
                return (x, y, rw, rh), region
        else:
            x = 0.0 + ox
            subj_right = x + keep[2] * rw
            if (width - pad_side) - subj_right >= 320:
                tx = subj_right + 36.0
                region = (tx, height * 0.14, max(280.0, width - pad_side - tx), height * 0.70)
                return (x, y, rw, rh), region

    x = offset(width, rw, left, right) + ox
    y = offset(height, rh, top, bottom) + oy
    region = (x + rw * text[0], y + rh * text[1], rw * (text[2] - text[0]), rh * (text[3] - text[1]))
    return (x, y, rw, rh), region


def _smart_frame_hero_css(
    hero_meta: dict[str, Any] | None,
    canvas_w: int,
    canvas_h: int,
    skeleton: str,
    title_bottom_px: int,
    bg_hex: str,
    is_dark: bool,
    hero_offset_x: int = 0,
    hero_offset_y: int = 0,
) -> tuple[str, str]:
    """
    Deterministic Subject-Avoidance & Non-Cropping Framing (`smart_frame_hero`):
    1. Custom uploaded horizontal photo on portrait canvas: full-width subject preservation
       + top/bottom `edge_extend_bg` seamless color extension (zero subject edge-cropping, zero headline clash!).
    2. Built-in wide illustration with `must_keep_bbox` (e.g. sc08_09 hiking man on left):
       calculates horizontal offset & scale so 100% of `must_keep_bbox` stays inside `[6%..94%]` of canvas width!
    3. `tactile_still_life` (e.g. book sc05_11 or crystal prism sc06_14) in S2 split:
       automatically shifts the hero container DOWN below the headline zone so the object never pokes the title!
    4. Supports declarative 3-second micro-tuning knobs (`hero_offset_x`, `hero_offset_y`).
    """
    if not hero_meta or not hero_meta.get("uri"):
        return "", ""

    uri = hero_meta["uri"]
    nat_w, nat_h = hero_meta.get("natural_size") or [1080, 1440]
    nat_ratio = nat_w / max(1, nat_h)
    can_ratio = canvas_w / max(1, canvas_h)
    carrier = hero_meta.get("carrier", "")
    is_custom = bool(hero_meta.get("is_custom"))
    must_keep = hero_meta.get("must_keep_bbox")
    subj = hero_meta.get("subject_bbox") or [0.15, 0.20, 0.85, 0.85]
    ext_bg = hero_meta.get("edge_extend_bg") or bg_hex
    bot_ext_bg = hero_meta.get("bottom_extend_bg") or bg_hex
    ox = int(hero_offset_x or 0)
    oy = int(hero_offset_y or 0)
    img_tf = f" transform:translate({ox}px,{oy}px);" if (ox or oy) else ""

    # Case A0: Custom uploaded wide horizontal photo on portrait/square canvas -> Full-Width Preserve Subject + Top/Bottom Edge-Color Extension!
    if is_custom and nat_ratio > can_ratio * 1.18 and canvas_h >= canvas_w:
        bx0, _, bx1, _ = must_keep or subj
        span_w = max(0.38, min(1.0, bx1 - bx0))
        # Ensure the entire detected horizontal subject span fits inside 92% of canvas width, while filling at least 100% canvas width
        render_w = max(canvas_w, min(int(canvas_w * 1.32), int((canvas_w * 0.92) / span_w)))
        render_h = int(round(render_w / nat_ratio))
        center_x = (bx0 + bx1) * 0.5
        left_shift = int(round(canvas_w * 0.5 - center_x * render_w)) + ox
        left_shift = min(0, max(canvas_w - render_w, left_shift))
        top_pos = max(max(160, title_bottom_px - 36), int((canvas_h - render_h) * 0.56)) + oy
        css = (
            f".hero-smart-stage {{ position:absolute; inset:0; width:{canvas_w}px; height:{canvas_h}px; overflow:hidden; z-index:1; "
            f"background:linear-gradient(180deg, {ext_bg} 0%, {ext_bg} 46%, {bot_ext_bg} 100%); }}\n"
            f".hero-smart-stage img {{ position:absolute; left:{left_shift}px; top:{top_pos}px; width:{render_w}px; height:{render_h}px; max-width:none; object-fit:cover; "
            f"-webkit-mask-image:linear-gradient(180deg,transparent 0%,#000 16%,#000 84%,transparent 100%); "
            f"mask-image:linear-gradient(180deg,transparent 0%,#000 16%,#000 84%,transparent 100%); }}\n"
            f".hero-smart-veil {{ position:absolute; inset:0; z-index:2; pointer-events:none; "
            f"background:linear-gradient(180deg, {bg_hex}E6 0%, {bg_hex}7A 26%, rgba(0,0,0,0) 46%, {bg_hex}C8 100%); }}\n"
        )
        html = f'<div class="hero-smart-stage"><img src="{uri}" alt="自定义横幅主视觉" data-allow-stretch="true"></div><div class="hero-smart-veil"></div>'
        return css, html

    # Case A1: Built-in Horizontal/Wide illustration with `must_keep_bbox` on portrait/square canvas (e.g. 图10 左侧男生完整入画!)
    if must_keep and nat_ratio > can_ratio * 1.35 and canvas_h >= canvas_w:
        mx0, my0, mx1, my1 = must_keep
        box_h = int(canvas_h * 0.77)
        render_h = int(box_h * 0.87)
        render_w = int(render_h * nat_ratio)
        target_left_px = 96
        left_shift = int(round(target_left_px - mx0 * render_w)) + ox
        left_shift = min(0, max(canvas_w - render_w, left_shift))
        bot_px = max(0, int(canvas_h * 0.045) - oy)
        css = (
            f".hero-smart-stage {{ position:absolute; left:0; bottom:0; width:{canvas_w}px; height:{box_h}px; overflow:hidden; z-index:1; }}\n"
            f".hero-smart-stage img {{ position:absolute; left:{left_shift}px; bottom:{bot_px}px; width:{render_w}px; height:{render_h}px; max-width:none; object-fit:cover; }}\n"
            f".hero-smart-veil {{ position:absolute; inset:0; z-index:2; pointer-events:none; "
            f"background: linear-gradient(180deg, {bg_hex} 0%, {bg_hex} 21%, rgba(255,255,255,0) 48%), "
            f"linear-gradient(0deg, {bg_hex} 0%, rgba(255,255,255,0) 13%); }}\n"
        )
        html = f'<div class="hero-smart-stage"><img src="{uri}" alt="主题视觉" data-allow-stretch="true"></div><div class="hero-smart-veil"></div>'
        return css, html

    # Case B: Still-life focal object (book / crystal prism) in S2 vertical split -> shift DOWN into golden middle window!
    if skeleton == "S2_asymmetric_2_1" and canvas_h > canvas_w and (
        carrier == "tactile_still_life" or (subj[1] < 0.34 and (subj[2] - subj[0]) < 0.78 and not is_dark)
    ):
        shift_top = max(140, min(360, title_bottom_px - 150) + oy)
        stage_h = int(canvas_h * 0.54)
        css = (
            f".hero-smart-stage {{ position:absolute; top:{shift_top}px; left:{ox}px; width:{canvas_w}px; height:{stage_h}px; overflow:hidden; z-index:1; }}\n"
            f".hero-smart-stage img {{ width:100%; height:100%; object-fit:cover; object-position:center 46%; }}\n"
            f".hero-smart-stage::after {{ content:''; position:absolute; inset:0; "
            f"background: linear-gradient(180deg, {bg_hex} 0%, rgba(255,255,255,0) 34%, rgba(255,255,255,0) 76%, {bg_hex} 100%); }}\n"
        )
        html = f'<div class="hero-smart-stage"><img src="{uri}" alt="主视觉静物"></div>'
        return css, html

    # Case B2: Bottom-anchored `text_bbox` portrait artworks (oriental_washi / festive_watercolor / studio_architecture)
    # used in S2 vertical split -> align `center bottom` in top-67% stage so bottom Chinese knots / workers stay whole!
    if (
        skeleton == "S2_asymmetric_2_1"
        and canvas_h > canvas_w
        and hero_meta.get("text_bbox")
        and hero_meta.get("ideal_text_zone") == "top"
        and carrier != "tactile_still_life"
    ):
        split_h = int(canvas_h * 0.67)
        top_veil = "rgba(8,14,26,0.36)" if is_dark else f"{bg_hex}C8"
        css = (
            f".hero-smart-stage {{ position:absolute; top:{oy}px; left:{ox}px; width:{canvas_w}px; height:{split_h}px; overflow:hidden; z-index:1; }}\n"
            f".hero-smart-stage img {{ width:100%; height:100%; object-fit:cover; object-position:center bottom; }}\n"
            f".hero-smart-stage::after {{ content:''; position:absolute; inset:0; "
            f"background: linear-gradient(180deg, {top_veil} 0%, rgba(0,0,0,0) 32%, rgba(0,0,0,0) 78%, {bg_hex} 100%); }}\n"
        )
        html = f'<div class="hero-smart-stage"><img src="{uri}" alt="主题主视觉"></div>'
        return css, html

    # Case C: Native Line-Art / Oriental Washi full-canvas crisp preservation (图1/图2/图4/图8!)
    if carrier in ("native_line_art", "oriental_washi"):
        if skeleton == "S1_full_focal":
            veil_bg = "none"
        elif subj[0] > 0.24:
            veil_bg = f"linear-gradient(90deg, {bg_hex}EB 0%, {bg_hex}AD 42%, rgba(255,255,255,0) 68%)"
        else:
            veil_bg = f"radial-gradient(circle at 50% 24%, {bg_hex}CC 0%, rgba(255,255,255,0) 58%)"
        css = (
            f".hero-smart-stage {{ position:absolute; inset:0; width:100%; height:100%; overflow:hidden; z-index:1; }}\n"
            f".hero-smart-stage img {{ width:100%; height:100%; object-fit:cover;{img_tf} }}\n"
            f".hero-smart-veil {{ position:absolute; inset:0; z-index:2; pointer-events:none; background:{veil_bg}; }}\n"
        )
        html = f'<div class="hero-smart-stage"><img src="{uri}" alt="原生线描主视觉"></div><div class="hero-smart-veil"></div>'
        return css, html

    # Case D: Default architectural / dark studio top-63% feathered or full-bleed stage
    if skeleton == "S2_asymmetric_2_1" and canvas_h > canvas_w:
        split_h = int(canvas_h * 0.63)
        top_tint = "rgba(10,17,32,0.42)" if is_dark else f"{bg_hex}D8"
        mid_tint = "rgba(10,17,32,0.62)" if is_dark else f"{bg_hex}55"
        css = (
            f".hero-smart-stage {{ position:absolute; top:{oy}px; left:{ox}px; width:{canvas_w}px; height:{split_h}px; overflow:hidden; z-index:1; }}\n"
            f".hero-smart-stage img {{ width:100%; height:100%; object-fit:cover; object-position:center 24%; }}\n"
            f".hero-smart-stage::after {{ content:''; position:absolute; inset:0; "
            f"background: linear-gradient(135deg, {top_tint} 0%, {mid_tint} 48%, rgba(0,0,0,0) 78%), "
            f"linear-gradient(180deg, rgba(0,0,0,0) 58%, {bg_hex} 100%); }}\n"
        )
        html = f'<div class="hero-smart-stage"><img src="{uri}" alt="主视觉背景"></div>'
        return css, html

    # Full-bleed stage (S1, S4)
    scrim = (
        "linear-gradient(180deg, rgba(8,14,26,0.34) 0%, rgba(8,14,26,0.74) 48%, rgba(8,14,26,0.94) 100%)"
        if is_dark
        else f"linear-gradient(180deg, {bg_hex}D9 0%, {bg_hex}66 42%, rgba(255,255,255,0.10) 75%, {bg_hex}CC 100%)"
    )
    css = (
        f".hero-smart-stage {{ position:absolute; inset:0; width:100%; height:100%; overflow:hidden; z-index:1; }}\n"
        f".hero-smart-stage img {{ width:100%; height:100%; object-fit:cover;{img_tf} }}\n"
        f".hero-smart-veil {{ position:absolute; inset:0; z-index:2; pointer-events:none; background:{scrim}; }}\n"
    )
    html = f'<div class="hero-smart-stage"><img src="{uri}" alt="全景主视觉"></div><div class="hero-smart-veil"></div>'
    return css, html


def _render_component_block(
    third_eye: dict[str, Any],
    pal: dict[str, Any],
    fpack: dict[str, Any],
    work_dir: Path,
    compact: bool = False,
) -> str:
    btype = (third_eye.get("block_type") or "grid_3_cards").strip().lower()
    items = third_eye.get("items") or []
    is_dark = bool(pal.get("dark"))
    ink = pal["ink"]
    muted = pal["muted"]
    acc = pal["accent"]
    acc2 = pal.get("accent2", acc)
    card_bg = "rgba(19,31,53,0.72)" if is_dark else "rgba(255,255,255,0.85)"

    if btype == "none" or not items and not third_eye.get("chart"):
        return ""

    if btype == "hairline_job_rows":
        rows = []
        for idx, it in enumerate(items[:5]):
            no = _esc(it.get("tag") or f"{idx + 1:02d}")
            t = _esc(it.get("title"))
            d = _esc(it.get("desc"))
            meta = _esc(it.get("meta") or it.get("right") or "")
            feat = "border-left:5px solid " + acc + ";" if idx == 0 else f"border-left:5px solid {ink};"
            pad = "16px 24px" if compact else "20px 28px"
            rows.append(
                f'<article class="c-row" style="display:flex;justify-content:space-between;align-items:center;'
                f'padding:{pad};background:{card_bg};{feat}margin-bottom:14px;gap:18px;">'
                f'<div style="min-width:0;"><h3 class="autofit-1line" style="font-size:{30 if compact else 34}px;font-weight:800;color:{ink};white-space:nowrap;margin-bottom:4px;">{t}</h3>'
                f'<p style="font-size:{25 if compact else 28}px;color:{muted};line-height:1.42;">{d}</p></div>'
                f'<div class="autofit-1line" style="font-family:var(--font-numeric);font-size:{28 if compact else 32}px;font-weight:700;color:{acc};white-space:nowrap;flex-shrink:0;">{no}{(" // " + meta) if meta else ""}</div>'
                f"</article>"
            )
        return f'<div class="block-rows">{"".join(rows)}</div>'

    if btype == "matrix_2x2":
        cells = []
        for idx, it in enumerate(items[:4]):
            tag = _esc(it.get("tag") or f"PRINCIPLE {idx + 1:02d}")
            t = _esc(it.get("title"))
            d = _esc(it.get("desc"))
            cells.append(
                f'<div style="border-left:4px solid {acc};padding-left:18px;">'
                f'<span style="font-family:var(--font-numeric);font-size:26px;font-weight:700;color:{acc};letter-spacing:0.1em;">{tag}</span>'
                f'<h3 class="autofit-1line" style="font-size:{30 if compact else 33}px;font-weight:800;color:{ink};margin:3px 0 6px;white-space:nowrap;">{t}</h3>'
                f'<p style="font-size:{25 if compact else 27}px;color:{muted};line-height:1.44;">{d}</p>'
                f"</div>"
            )
        box_bg = "rgba(19,31,53,0.82)" if is_dark else "rgba(252,253,255,0.86)"
        return (
            f'<div style="background:{box_bg};border:2px solid {acc};padding:{24 if compact else 30}px {28 if compact else 36}px;">'
            f'<div style="display:grid;grid-template-columns:1fr 1fr;gap:{20 if compact else 26}px 36px;">{"".join(cells)}</div></div>'
        )

    if btype == "numbered_alert_bars":
        bars = []
        for idx, it in enumerate(items[:5]):
            no = _esc(it.get("tag") or f"{idx + 1:02d}")
            t = _esc(it.get("title"))
            d = _esc(it.get("desc"))
            bars.append(
                f'<article style="display:grid;grid-template-columns:82px 1fr;align-items:center;'
                f'background:{card_bg};border-left:6px solid {acc};padding:{18 if compact else 24}px 28px;margin-bottom:16px;">'
                f'<div style="font-family:var(--font-numeric);font-size:50px;font-weight:700;color:{acc};line-height:1;">{no}</div>'
                f'<div><h3 class="autofit-1line" style="font-size:{31 if compact else 35}px;font-weight:800;color:{ink};margin-bottom:4px;white-space:nowrap;">{t}</h3>'
                f'<p style="font-size:{26 if compact else 28}px;color:{muted};line-height:1.42;">{d}</p></div>'
                f"</article>"
            )
        return f'<div class="block-alerts">{"".join(bars)}</div>'

    if btype == "timeline_spine_list":
        slots = []
        for idx, it in enumerate(items[:6]):
            tm = _esc(it.get("time") or it.get("tag") or f"{9 + idx:02d}:00")
            t = _esc(it.get("title"))
            d = _esc(it.get("desc"))
            feat = bool(it.get("featured"))
            bg_s = f"linear-gradient(90deg, {acc}38 0%, {card_bg} 100%)" if feat else card_bg
            bd_s = f"1.5px solid {acc}" if feat else f"1px solid {pal['border']}"
            dot_sz = 20 if feat else 14
            dot_left = -52 if feat else -49
            dot_col = acc if feat else muted
            glow = f"box-shadow:0 0 14px {acc};" if feat else ""
            tm_col = acc if feat else muted
            slots.append(
                f'<article style="position:relative;margin-left:80px;padding:{26 if feat else 22}px 26px;'
                f'background:{bg_s};border:{bd_s};border-radius:10px;display:grid;grid-template-columns:124px 1fr;align-items:center;gap:16px;margin-bottom:18px;">'
                f'<i style="position:absolute;left:{dot_left}px;top:50%;transform:translateY(-50%);width:{dot_sz}px;height:{dot_sz}px;'
                f'border-radius:50%;background:{dot_col};border:3px solid {pal["bg"]};{glow}display:block;"></i>'
                f'<div style="font-family:var(--font-numeric);font-size:{46 if feat else 42}px;font-weight:700;color:{tm_col};">{tm}</div>'
                f'<div style="min-width:0;"><h3 class="autofit-1line" style="font-size:{33 if feat else 31}px;font-weight:800;color:{ink};margin-bottom:4px;white-space:nowrap;">{t}</h3>'
                f'<p class="autofit-1line" style="font-size:27px;color:{muted};white-space:nowrap;">{d}</p></div>'
                f"</article>"
            )
        return f'<div class="block-timeline">{"".join(slots)}</div>'

    if btype == "prize_stagger_stage":
        cards = []
        n = min(3, max(1, len(items)))
        transforms = [
            ("rotate(-2.2deg) translateY(10px)", "#F59E0B", "#FEF3C7", "#B45309", "1"),
            ("translateY(-12px) scale(1.04)", acc, "#FEE2E2", acc, "3"),
            ("rotate(2.2deg) translateY(10px)", acc2, "#CCFBF1", "#0F766E", "1"),
        ]
        for idx, it in enumerate(items[:3]):
            tf, bcol, pbg, pcol, z = transforms[idx if n == 3 else 1]
            img_ref = it.get("image") or it.get("file")
            img_html = ""
            if img_ref:
                pr = prepare_prize_image(img_ref, work_dir)
                img_html = f'<img src="{pr["uri"]}" alt="{_esc(it.get("title"))}" style="width:100%;height:{230 if compact else 276}px;object-fit:contain;margin-bottom:12px;border-radius:12px;">'
            tier = _esc(it.get("tag") or f"好礼 {idx + 1}")
            title = _esc(it.get("title"))
            cards.append(
                f'<article style="background:rgba(255,255,255,0.95);border-radius:22px;padding:18px 14px 22px;text-align:center;'
                f'border:3px solid {bcol};transform:{tf};z-index:{z};box-shadow:0 16px 34px rgba(0,0,0,0.10);">'
                f'{img_html}'
                f'<div class="autofit-1line" style="display:inline-block;background:{pbg};color:{pcol};font-size:22px;font-weight:900;padding:5px 14px;border-radius:999px;margin-bottom:8px;white-space:nowrap;">{tier}</div>'
                f'<h3 class="autofit-1line" style="font-size:30px;font-weight:900;color:#1F1215;white-space:nowrap;">{title}</h3>'
                f"</article>"
            )
        extra_sessions = third_eye.get("sessions") or []
        sess_html = ""
        if extra_sessions:
            sc = []
            for si, ss in enumerate(extra_sessions[:2]):
                b_c = "#FF5A36" if si == 0 else acc2
                sc.append(
                    f'<div style="background:rgba(255,255,255,0.92);border-left:7px solid {b_c};padding:20px 24px;border-radius:14px;">'
                    f'<strong class="autofit-1line" style="font-size:30px;color:#102A28;display:block;margin-bottom:6px;white-space:nowrap;">{_esc(ss.get("title"))}</strong>'
                    f'<p style="font-size:27px;color:#3B5E5B;line-height:1.42;">{_esc(ss.get("desc"))}</p></div>'
                )
            sess_html = f'<div data-allow-dup="true" style="display:grid;grid-template-columns:1fr 1fr;gap:20px;margin-top:26px;">{"".join(sc)}</div>'
        return f'<div style="display:grid;grid-template-columns:repeat({n},1fr);gap:20px;align-items:center;margin:14px 0;">{"".join(cards)}</div>{sess_html}'

    if btype == "chart_kpi_combo":
        ch = third_eye.get("chart") or {}
        svg_html = ""
        if ch.get("items"):
            svg_str = render_chart_svg(
                ch.get("type", "bar"),
                ch["items"],
                title=ch.get("title", ""),
                unit=ch.get("unit", "%"),
                palette=pal,
            )
            c_lbl = _esc(ch.get("header") or "")
            lbl_html = f'<div style="font-size:24px;font-weight:800;color:{acc};letter-spacing:0.08em;margin-bottom:8px;">{c_lbl}</div>' if c_lbl else ""
            svg_html = (
                f'<div style="background:{card_bg};border:1.5px solid {pal["border"]};border-radius:14px;padding:20px 26px;margin-bottom:20px;">'
                f'{lbl_html}{svg_str}</div>'
            )
        cols = min(3, max(1, len(items)))
        feats = []
        for it in items[:3]:
            t = _esc(it.get("title"))
            d = _esc(it.get("desc"))
            stat = _esc(it.get("stat") or "")
            st_html = f'<strong style="font-family:var(--font-numeric);font-size:46px;color:{acc};display:block;line-height:1.05;margin-bottom:4px;">{stat}</strong>' if stat else ""
            feats.append(
                f'<div style="background:{card_bg};border-top:4px solid {acc};padding:18px 20px;">'
                f'{st_html}'
                f'<h3 class="autofit-1line" style="font-size:30px;font-weight:800;color:{ink};margin-bottom:6px;white-space:nowrap;">{t}</h3>'
                f'<p style="font-size:26px;color:{muted};line-height:1.44;">{d}</p></div>'
            )
        grid_html = f'<div style="display:grid;grid-template-columns:repeat({cols},1fr);gap:18px;">{"".join(feats)}</div>' if feats else ""
        return f"<div>{svg_html}{grid_html}</div>"

    # Default: `grid_3_cards` (supports 2..4 cards)
    cols = min(4, max(1, len(items)))
    cards = []
    for idx, it in enumerate(items[:4]):
        tag = _esc(it.get("tag") or f"0{idx + 1}")
        t = _esc(it.get("title"))
        d = _esc(it.get("desc"))
        cards.append(
            f'<article style="background:{card_bg};border-top:4px solid {acc};padding:{18 if compact else 24}px {18 if compact else 22}px;">'
            f'<span style="font-family:var(--font-numeric);font-size:34px;font-weight:700;color:{acc};display:block;margin-bottom:8px;line-height:1;">{tag}</span>'
            f'<h3 class="autofit-1line" style="font-size:{29 if compact else 32}px;font-weight:800;color:{ink};margin-bottom:8px;">{t}</h3>'
            f'<p style="font-size:{25 if compact else 27}px;line-height:1.45;color:{muted};">{d}</p>'
            f"</article>"
        )
    return f'<div style="display:grid;grid-template-columns:repeat({cols},1fr);gap:20px;">{"".join(cards)}</div>'


def _render_footer_dock(
    footer: dict[str, Any],
    pal: dict[str, Any],
    work_dir: Path,
    compact: bool = False,
    stacked: bool = False,
) -> str:
    if not footer:
        return ""
    p_txt = _esc(footer.get("primary"))
    s_txt = _esc(footer.get("secondary"))
    qr_info = prepare_qrcode(
        footer.get("qr_source"),
        work_dir,
        fg="#0F1E36" if not pal.get("dark") else "#111827",
        bg="#FFFFFF",
    )
    is_dark = bool(pal.get("dark"))
    ink = pal["ink"]
    muted = pal["muted"]
    acc = pal["accent"]

    if qr_info:
        qr_inner = (
            qr_info["svg"]
            if qr_info["kind"] == "svg"
            else f'<img src="{qr_info["uri"]}" alt="报名二维码" style="width:100%;height:100%;object-fit:contain;">'
        )
        dock_bg = "rgba(19,31,53,0.90)" if is_dark else "rgba(255,255,255,0.92)"
        q_sz = 108 if compact else 124
        s_fs = 25 if compact else 28
        s_div = f'<div class="autofit-1line" style="font-size:{s_fs}px;color:{muted};white-space:nowrap;">{s_txt}</div>' if s_txt else ""
        return (
            f'<footer class="footer-dock" style="background:{dock_bg};border:1.5px solid {pal["border"]};border-radius:16px;'
            f'padding:{18 if compact else 24}px {24 if compact else 32}px;display:grid;grid-template-columns:1fr {q_sz}px;align-items:center;gap:24px;">'
            f'<div style="min-width:0;">'
            f'<div class="autofit-1line" style="font-size:{28 if compact else 32}px;font-weight:800;color:{ink};margin-bottom:6px;white-space:nowrap;">{p_txt}</div>'
            f'{s_div}'
            f'</div>'
            f'<div style="width:{q_sz}px;height:{q_sz}px;background:#FFFFFF;padding:8px;border-radius:12px;border:1px solid #E2E8F0;display:flex;align-items:center;justify-content:center;">{qr_inner}</div>'
            f"</footer>"
        )

    # No QR -> Clean single-line dual-end architectural colophon!
    bar_bg = "rgba(16,28,46,0.88)" if is_dark else pal.get("ink", "#122033")
    bar_fg = "#F8FAFC"
    bar_acc = acc if is_dark else "#FCD34D"
    s_fs2 = 24 if stacked else (25 if compact else 27)
    p_fs2 = 25 if stacked else (26 if compact else 28)
    layout_css = (
        "display:flex;flex-direction:column;align-items:flex-start;gap:6px;"
        if stacked
        else "display:flex;justify-content:space-between;align-items:center;gap:20px;white-space:nowrap;"
    )
    if footer.get("style") == "minimal_line":
        s_min = f'<div class="autofit-1line" style="font-size:{s_fs2}px;font-weight:700;color:{acc};white-space:nowrap;max-width:100%;">{s_txt}</div>' if s_txt else ""
        return (
            f'<footer class="footer-dock" style="border-top:1.5px solid {pal["border"]};padding-top:16px;{layout_css}">'
            f'<div class="autofit-1line" style="font-size:{p_fs2}px;font-weight:700;color:{ink};white-space:nowrap;max-width:100%;">{p_txt}</div>'
            f'{s_min}'
            f"</footer>"
        )

    s_bar = f'<div class="autofit-1line" style="font-size:{s_fs2}px;font-weight:700;color:{bar_acc};white-space:nowrap;max-width:100%;">{s_txt}</div>' if s_txt else ""
    return (
        f'<footer class="footer-dock" style="background:{bar_bg};color:{bar_fg};padding:{16 if stacked else (18 if compact else 22)}px {22 if stacked else (24 if compact else 32)}px;'
        f'border-radius:10px;{layout_css}">'
        f'<div class="autofit-1line" style="font-size:{p_fs2}px;font-weight:700;white-space:nowrap;max-width:100%;">{p_txt}</div>'
        f'{s_bar}'
        f"</footer>"
    )


def compile_poster_html(spec: dict[str, Any], out_html: str | Path) -> dict[str, Any]:
    """Compile `poster_spec.json` dict into a standalone offline HTML file."""
    dst_html = Path(out_html).resolve()
    dst_html.parent.mkdir(parents=True, exist_ok=True)
    work_dir = dst_html.parent / "_media_cache"

    canvas_cfg = spec.get("canvas") or {}
    aspect = str(canvas_cfg.get("aspect") or "9:16").strip()
    if aspect not in ASPECT_DIMS:
        aspect = "9:16"
    W, H = ASPECT_DIMS[aspect]
    is_landscape = W > H
    is_square = W == H

    skeleton = str(canvas_cfg.get("skeleton") or "S2_asymmetric_2_1").strip()
    # Automatic spatial coordinate translation: vertical S2 split rotates to S3 horizontal split on 4:3, 16:9, 2.35:1!
    if is_landscape and skeleton in ("S2_asymmetric_2_1", "S4_spine_cascade"):
        skeleton = "S3_editorial_siderail"
    if is_square and skeleton == "S4_spine_cascade":
        skeleton = "S2_asymmetric_2_1"

    # Resolve backdrop (curated hero_id OR custom user backdrop file)
    backdrop_cfg = spec.get("backdrop") or {}
    custom_bg = backdrop_cfg.get("custom_file")
    hero_meta = None
    auto_pal = None
    inferred_fpack = None
    if custom_bg:
        hero_meta = analyze_custom_backdrop(custom_bg)
        auto_pal = hero_meta["palette"]
    elif backdrop_cfg.get("hero_id"):
        hero_meta = get_hero_entry(backdrop_cfg["hero_id"])
        if hero_meta and hero_meta.get("text_bbox") and not canvas_cfg.get("skeleton"):
            skeleton = "S1_full_focal"
        if hero_meta:
            inferred_mood, inferred_fpack = _infer_hero_mood_and_font(hero_meta)
            if not canvas_cfg.get("mood"):
                auto_pal = get_mood_palette(inferred_mood)

    fpack_id = str(canvas_cfg.get("font_pack") or inferred_fpack or "T3_kinetic_tech").strip()
    fpack = FONT_PACKS.get(fpack_id, FONT_PACKS["T3_kinetic_tech"])

    pal = auto_pal if (auto_pal and not canvas_cfg.get("mood")) else get_mood_palette(canvas_cfg.get("mood"))

    # Opt-in Brand VI (strictly OFF unless `brand.opt_in == True`)
    brand_cfg = spec.get("brand") or {}
    brand_html = ""
    if brand_cfg.get("opt_in") and brand_cfg.get("brand_id"):
        b_pal = get_brand_palette(brand_cfg["brand_id"], dark=bool(pal.get("dark")))
        if b_pal and brand_cfg.get("use_palette", True):
            pal.update(b_pal)
            pal.setdefault("surface_muted", pal["surface"])
        brand_html = render_brand_mark_html(
            brand_cfg.get("brand_mark", ""),
            pal["accent"],
            dark_bg=bool(pal.get("dark")),
            use_brand_logo=True,
            brand_id=brand_cfg["brand_id"],
        )

    is_dark = bool(pal.get("dark"))
    bg_hex = pal["bg"]
    ink = pal["ink"]
    h1_color = pal.get("headline_ink") or ink
    muted = pal["muted"]
    acc = pal["accent"]
    acc2 = pal.get("accent2", acc)

    first_eye = spec.get("first_eye") or {}
    second_eye = spec.get("second_eye") or {}
    third_eye = spec.get("third_eye") or {}

    org_raw = str(second_eye.get("org_name") or "").strip()
    kicker_raw = str(second_eye.get("kicker") or "").strip()
    pill_raw = str(first_eye.get("pill") or "").strip()
    mega_stat = str(first_eye.get("mega_stat") or "").strip()
    h_lines = _normalize_lines(first_eye.get("headline") or "")
    h_style = str(first_eye.get("headline_style") or "clean_left").strip()
    h_scale = float(first_eye.get("headline_scale") or 1.0)
    sub_raw = str(second_eye.get("subtitle") or "").strip()
    hero_ox = int(backdrop_cfg.get("hero_offset_x") or 0)
    hero_oy = int(backdrop_cfg.get("hero_offset_y") or 0)
    block_oy = int(third_eye.get("block_offset_y") or 0)
    block_shift_css = f"transform:translateY({block_oy}px);" if block_oy else ""

    # enforce One-Break Rule: bouncy_wave or micro_stagger or vertical_rl ONLY in S1_full_focal (or playful S4 carnival)
    if skeleton != "S1_full_focal" and h_style in ("micro_stagger", "vertical_rl"):
        h_style = "clean_left"

    header_html = ""
    if brand_html or org_raw or kicker_raw:
        org_font = fpack["org_font"]
        # Protect top-left header legibility when hero subject starts at top-left corner (e.g. foliage/branches)
        hdr_subj = (hero_meta or {}).get("subject_bbox") or [0.5, 0.5, 1.0, 1.0]
        hdr_halo = ""
        if skeleton == "S1_full_focal" and hdr_subj[0] < 0.14 and hdr_subj[1] < 0.14:
            hdr_halo = (
                "text-shadow:0 2px 10px rgba(0,0,0,0.75);"
                if is_dark
                else f"background:{bg_hex}CC;padding:4px 12px;border-radius:6px;"
            )
        bm_span = f'<span data-slot="brand_mark">{brand_html}</span>' if brand_html else ""
        org_span = (
            f'<span data-slot="org_name" style="font-family:{org_font};font-size:27px;font-weight:800;'
            f'color:{ink};letter-spacing:0.07em;{hdr_halo}">{_esc(org_raw)}</span>'
            if org_raw
            else ""
        )
        left_hd = f'<div style="display:flex;align-items:center;gap:14px;">{bm_span}{org_span}</div>'
        right_hd = (
            f'<span data-slot="kicker" style="font-family:var(--font-numeric);font-size:25px;font-weight:700;'
            f'letter-spacing:0.18em;color:{acc};">{_esc(kicker_raw)}</span>'
            if kicker_raw
            else ""
        )
        header_html = f'<header style="display:flex;justify-content:space-between;align-items:center;gap:20px;">{left_hd}{right_hd}</header>'

    font_css = get_local_font_css()
    grain_cls = "grain-overlay dark" if is_dark else "grain-overlay"
    pad_x = 64 if (is_square or aspect == "2.35:1") else 80
    pad_y = 48 if (is_square or aspect == "2.35:1") else 64
    compact = is_square or is_landscape

    # =========================================================================
    # Branch 1: S3_editorial_siderail (Vertical 64:36 OR Landscape 4:3 / 16:9 / 2.35:1)
    # =========================================================================
    if skeleton == "S3_editorial_siderail":
        left_w = int(W * (0.56 if is_landscape else 0.63))
        right_w = W - left_w
        h1_px = _calc_headline_px(h_lines, fpack["h1_base"], left_w - pad_x * 2 + 20, aspect, "clean_left", scale=h_scale)
        h1_html = _render_headline_html(h_lines, "clean_left", h1_px, h1_color, acc, acc2)
        s3_tf = f"transform:translate({hero_ox}px,{hero_oy}px);" if (hero_ox or hero_oy) else ""
        hero_img = (
            f'<img src="{hero_meta["uri"]}" alt="主视觉" style="position:absolute;inset:0;width:100%;height:100%;object-fit:cover;{s3_tf}">'
            if hero_meta
            else ""
        )
        scrim = (
            f"linear-gradient(90deg, {bg_hex}EB 0%, {bg_hex}A8 58%, {pal['surface_muted']} 100%)"
            if is_landscape
            else f"linear-gradient(180deg, {bg_hex}EA 0%, {bg_hex}A6 32%, rgba(0,0,0,0) 62%)"
        )
        block_html = _render_component_block(third_eye, pal, fpack, work_dir, compact=True)
        foot_html = _render_footer_dock(
            third_eye.get("footer") or {},
            pal,
            work_dir,
            compact=True,
            stacked=(right_w < 780 and aspect != "2.35:1"),
        )

        custom_css = f"""
        .poster-canvas {{ width:{W}px; height:{H}px; background:{bg_hex}; color:{ink}; font-family:{fpack['body_font']}; display:grid; grid-template-columns:{left_w}px {right_w}px; }}
        .main-title {{ font-family:{fpack['h1_font']}; font-weight:{fpack['h1_weight']}; line-height:1.15; letter-spacing:{fpack['letter_spacing']}; }}
        """
        pill_html = f'<div class="autofit-1line" style="display:inline-block;background:{acc};color:{"#111" if is_dark else "#FFF"};font-size:24px;font-weight:800;padding:8px 22px;border-radius:6px;margin-bottom:22px;white-space:nowrap;">{_esc(pill_raw)}</div>' if pill_raw else ""
        sub_html = f'<p style="margin-top:20px;font-family:{fpack["sub_font"]};font-weight:{fpack["sub_weight"]};font-size:{31 if compact else 34}px;line-height:1.48;color:{muted};">{_esc(sub_raw)}</p>' if sub_raw else ""

        if aspect == "2.35:1":
            # Ultra-wide banner: left headline + subtitle, right clean focal image & pill dock
            body = f"""
            <div class="poster-canvas">
              <div class="{grain_cls}"></div>
              <div style="position:relative;height:{H}px;padding:{pad_y}px {pad_x}px;display:flex;flex-direction:column;justify-content:space-between;z-index:5;">
                {header_html}
                <div>{pill_html}{h1_html}{sub_html}</div>
                {foot_html}
              </div>
              <div style="position:relative;height:{H}px;overflow:hidden;">
                {hero_img}
                <div style="position:absolute;inset:0;background:linear-gradient(90deg,{bg_hex} 0%,rgba(255,255,255,0) 38%);"></div>
              </div>
            </div>
            """
        else:
            body = f"""
            <div class="poster-canvas">
              <div class="{grain_cls}"></div>
              <section style="position:relative;height:{H}px;overflow:hidden;padding:{pad_y}px {pad_x - 12}px;display:flex;flex-direction:column;justify-content:space-between;">
                {hero_img}
                <div style="position:absolute;inset:0;background:{scrim};"></div>
                <div style="position:relative;z-index:5;">{header_html}</div>
                <div style="position:relative;z-index:5;margin-top:{'-36px' if is_landscape else '24px'};margin-bottom:auto;padding-top:{38 if is_landscape else 18}px;">
                  {pill_html}{h1_html}{sub_html}
                </div>
              </section>
              <aside style="position:relative;z-index:8;height:{H}px;background:{pal['surface_muted']};border-left:1.5px solid {pal['border']};padding:{pad_y}px {44 if not is_landscape else 54}px;display:flex;flex-direction:column;justify-content:space-between;">
                <div style="margin:auto 0;{block_shift_css}">{block_html}</div>
                {foot_html}
              </aside>
            </div>
            """

    # =========================================================================
    # Branch 2: S1_full_focal (Full-Bleed Optical 37% Off-Center / Vertical Oriental / Bouncy Outdoor)
    # =========================================================================
    elif skeleton == "S1_full_focal":
        hero_css, hero_html = _smart_frame_hero_css(hero_meta, W, H, skeleton, 440, bg_hex, is_dark, hero_ox, hero_oy)
        foot_html = _render_footer_dock(third_eye.get("footer") or {}, pal, work_dir, compact=compact)
        raw_b = _render_component_block(third_eye, pal, fpack, work_dir, compact=True) if third_eye.get("items") else ""
        block_html = f'<div style="{block_shift_css}">{raw_b}</div>' if (raw_b and block_shift_css) else raw_b

        if h_style == "vertical_rl":
            seal_txt = _esc(first_eye.get("seal") or "笃行").replace(" ", "<br>")
            if len(seal_txt) == 4 and "<br>" not in seal_txt:
                seal_txt = seal_txt[:2] + "<br>" + seal_txt[2:]
            v_main = _esc("".join(h_lines))
            sub_font_v = fpack["sub_font"]
            # Subject-aware left/right mirror: if right side has plum branches/lanterns (must_keep_bbox[2] > 0.72 & [0] > 0.30),
            # place vertical calligraphy cleanly in the open left Xuan-paper space!
            mk_box = (hero_meta or {}).get("must_keep_bbox") or (hero_meta or {}).get("subject_bbox") or [0.04, 0.35, 0.60, 0.94]
            right_busy = mk_box[2] > 0.72 and mk_box[0] > 0.28
            v_top = (pad_y + 66) if header_html else 118
            ftr_reserve_v = 110 if foot_html else 40
            max_col_h = min(int(H * 0.59), H - v_top - pad_y - ftr_reserve_v)
            if not right_busy and mk_box[1] > 0.48 and mk_box[2] > 0.75:
                # Full-width bottom subject -> keep vertical calligraphy above subject crown
                max_col_h = min(max_col_h, max(360, int(H * mk_box[1]) - v_top - 16))
            v_font_px = min(90, max(64, int((max_col_h - 16) / max(4.2, len("".join(h_lines)) * 1.18))))
            v_pos_css = f"left:{pad_x + 20}px;flex-direction:row;" if right_busy else "right:108px;flex-direction:row-reverse;"
            v_sub_html = (
                f'<p style="writing-mode:vertical-rl;font-family:{sub_font_v};font-size:36px;line-height:1.54;'
                f'letter-spacing:0.12em;color:{muted};padding-top:44px;height:{max(300, max_col_h - 48)}px;">{_esc(sub_raw)}</p>'
                if sub_raw
                else ""
            )
            custom_css = f"""
            .poster-canvas {{ width:{W}px; height:{H}px; background:{bg_hex}; color:{ink}; font-family:{fpack['body_font']}; }}
            {hero_css}
            """
            body = f"""
            <div class="poster-canvas">
              <div class="{grain_cls}"></div>
              {hero_html}
              <div style="position:relative;z-index:12;height:100%;padding:{pad_y}px {pad_x}px;display:flex;flex-direction:column;justify-content:space-between;">
                {header_html}
                <section style="position:absolute;top:{v_top}px;{v_pos_css}display:flex;align-items:flex-start;gap:34px;">
                  <div role="heading" style="writing-mode:vertical-rl;font-family:{fpack['h1_font']};font-size:{v_font_px}px;font-weight:700;line-height:1.20;letter-spacing:0.08em;color:{h1_color};height:{max_col_h}px;white-space:nowrap;">{v_main}</div>
                  {v_sub_html}
                  <div style="width:64px;height:64px;background:#B8332A;color:#FAF6F0;font-family:var(--font-art-serif);font-size:25px;font-weight:700;display:flex;align-items:center;justify-content:center;border-radius:4px;line-height:1.12;text-align:center;margin-top:44px;">{seal_txt}</div>
                </section>
                <div style="margin-top:auto;">{foot_html}</div>
              </div>
            </div>
            """
        else:
            zone = None
            has_real_hdr = bool(header_html)
            ftr_cfg = third_eye.get("footer") or {}
            has_real_ftr = bool(ftr_cfg.get("primary") or ftr_cfg.get("secondary") or ftr_cfg.get("qr_source"))
            safe_y0 = (pad_y + 58) if has_real_hdr else max(38, pad_y - 12)
            ftr_h_est = (164 if ftr_cfg.get("qr_source") else (84 if ftr_cfg.get("style") == "minimal_line" else 108)) if has_real_ftr else 0
            safe_y1 = H - pad_y - ftr_h_est - (16 if has_real_ftr else 0)

            if hero_meta and hero_meta.get("text_bbox") and not block_html and h_style in ("clean_left", "micro_stagger"):
                (x, y, rw, rh), zone = _focal_frame(hero_meta, W, H, hero_ox, hero_oy)
                ext_c = hero_meta["edge_extend_bg"]
                if not canvas_cfg.get("mood") and not brand_cfg.get("opt_in"):
                    bg_hex = ext_c
                    ext_rgb = hex_to_rgb(ext_c, (245, 240, 232))
                    # Ensure WCAG AA contrast while preserving Grandmother's primary vs secondary value hierarchy!
                    if contrast_ratio(hex_to_rgb(h1_color), ext_rgb) < 5.2:
                        h1_color = "#FFFFFF" if hero_meta.get("tone") == "dark" else "#1E1410"
                    if contrast_ratio(hex_to_rgb(muted), ext_rgb) < 4.5:
                        muted = "#D8E0EA" if hero_meta.get("tone") == "dark" else "#52413A"

                # Seamless directional edge-feathering into `edge_extend_bg` (zero hard-cut blur(40px) sidebars!)
                masks = []
                if x > 2.0 or (x + rw) < (W - 2.0):
                    ls = "transparent 0%, #000 18%" if x > 2.0 else "#000 0%"
                    rs = "#000 82%, transparent 100%" if (x + rw) < (W - 2.0) else "#000 100%"
                    masks.append(f"linear-gradient(90deg, {ls}, {rs})")
                if y > 2.0 or (y + rh) < (H - 2.0):
                    ts = "transparent 0%, #000 16%" if y > 2.0 else "#000 0%"
                    bs = "#000 84%, transparent 100%" if (y + rh) < (H - 2.0) else "#000 100%"
                    masks.append(f"linear-gradient(180deg, {ts}, {bs})")
                mask_css = ""
                if len(masks) == 1:
                    mask_css = f"-webkit-mask-image:{masks[0]};mask-image:{masks[0]};"
                elif len(masks) == 2:
                    mask_css = (
                        f"-webkit-mask-image:{masks[0]},{masks[1]};-webkit-mask-composite:source-in;"
                        f"mask-image:{masks[0]},{masks[1]};mask-composite:intersect;"
                    )

                uri = _esc(hero_meta["uri"])
                hero_html = f'<div class="hero-smart-stage"><img src="{uri}" alt="主视觉"></div>'
                hero_css = (
                    f".hero-smart-stage {{position:absolute;inset:0;overflow:hidden;background:{ext_c};}}\n"
                    f".hero-smart-stage img {{position:absolute;left:{round(x,2)}px;top:{round(y,2)}px;width:{round(rw,2)}px;height:{round(rh,2)}px;{mask_css}}}\n"
                )

            title_w = int(zone[2]) if zone else W - pad_x * 2
            max_ch = max((len(ln) for ln in h_lines), default=6)
            eff_base = fpack["h1_base"] + (16 if (not block_html and max_ch <= 5 and not has_real_hdr) else 0)
            h1_px = _calc_headline_px(h_lines, eff_base, title_w, aspect, h_style, scale=h_scale)
            pill_gap = 22
            sub_gap = 20

            if zone:
                zx, zy, zw, zh = zone
                avail_y1 = safe_y1
                if hero_meta and hero_meta.get("ideal_text_zone") == "top" and hero_meta.get("must_keep_bbox"):
                    subj_y_top = y + hero_meta["must_keep_bbox"][1] * rh
                    if subj_y_top > safe_y0 + 180:
                        avail_y1 = min(avail_y1, subj_y_top - 12)
                avail_span = max(160.0, avail_y1 - safe_y0)
                sub_lines_est = max(1, int((len(sub_raw) * 35) / max(240.0, zw)) + 1) if sub_raw else 0

                def _est_sec_height(px_val: int, p_gap: int, s_gap: int) -> int:
                    return (
                        (44 + p_gap if pill_raw else 0)
                        + len(h_lines) * int(px_val * 1.20)
                        + (s_gap + sub_lines_est * 50 if sub_raw else 0)
                    )

                est_h = _est_sec_height(h1_px, pill_gap, sub_gap)
                if est_h > avail_span:
                    pill_gap = 12
                    sub_gap = 12
                    est_h = _est_sec_height(h1_px, pill_gap, sub_gap)
                    while h1_px > 62 and est_h > avail_span:
                        h1_px -= 2
                        est_h = _est_sec_height(h1_px, pill_gap, sub_gap)

                ideal_top = zy + max(0.0, (zh - est_h) * 0.40)
                clamped_top = max(float(safe_y0), min(ideal_top, max(float(safe_y0), avail_y1 - est_h)))
                stage_pos = (
                    f"position:absolute;left:{round(zx,1)}px;top:{round(clamped_top,1)}px;"
                    f"width:{round(zw,1)}px;overflow-wrap:anywhere;"
                )
                if not header_html:
                    header_html = "<div></div>"
            else:
                stage_pos = (
                    "margin-top:24px;"
                    if (h_style == "bouncy_wave" or block_html or is_square)
                    else "margin-top:auto;margin-bottom:auto;transform:translateY(-42px);"
                )

            h1_html = _render_headline_html(h_lines, h_style, h1_px, h1_color, acc, acc2)
            pill_html = f'<div class="autofit-1line" style="display:inline-block;background:{acc};color:{"#111" if is_dark else "#FFF"};font-size:25px;font-weight:800;padding:9px 26px;border-radius:999px;margin-bottom:{pill_gap}px;white-space:nowrap;">{_esc(pill_raw)}</div>' if pill_raw else ""
            sub_pad = "padding-left:60px;" if (h_style == "micro_stagger" and len(h_lines) >= 2) else ""
            sub_html = f'<p style="margin-top:{sub_gap}px;{sub_pad}font-family:{fpack["sub_font"]};font-weight:{fpack["sub_weight"]};font-size:{33 if compact else 37}px;line-height:1.50;color:{ink if h_style=="bouncy_wave" else muted};">{_esc(sub_raw)}</p>' if sub_raw else ""
            custom_css = f"""
            .poster-canvas {{ width:{W}px; height:{H}px; background:{bg_hex}; color:{ink}; font-family:{fpack['body_font']}; }}
            .main-title {{ font-family:{fpack['h1_font']}; font-weight:{fpack['h1_weight']}; line-height:1.18; letter-spacing:{fpack['letter_spacing']}; }}
            {hero_css}
            """
            body = f"""
            <div class="poster-canvas">
              <div class="{grain_cls}"></div>
              {hero_html}
              <div style="position:relative;z-index:12;height:100%;padding:{pad_y}px {pad_x}px;display:flex;flex-direction:column;justify-content:space-between;">
                {header_html}
                <section style="{stage_pos}">
                  {pill_html}{h1_html}{sub_html}
                </section>
                <div style="display:flex;flex-direction:column;gap:20px;">
                  {block_html}
                  {foot_html}
                </div>
              </div>
            </div>
            """

    # =========================================================================
    # Branch 3: S4_spine_cascade (Vertical Spine / Dark Timeline / Full-Canvas Carnival)
    # =========================================================================
    elif skeleton == "S4_spine_cascade":
        btype = (third_eye.get("block_type") or "grid_3_cards").strip().lower()
        is_carnival = btype == "prize_stagger_stage"
        hero_css, hero_html = _smart_frame_hero_css(hero_meta, W, H, skeleton, 460, bg_hex, is_dark, hero_ox, hero_oy)

        # 图3 Dark Summit Enhancement: auto-inject softly blurred glowing compute matrix behind dark headline!
        ambient_html = ""
        amb_id = backdrop_cfg.get("ambient_hero_id") or ("sc06_04" if (is_dark and btype == "timeline_spine_list") else None)
        if amb_id:
            amb_entry = get_hero_entry(amb_id)
            if amb_entry:
                ambient_html = (
                    f'<div style="position:absolute;top:32px;right:-40px;width:1000px;height:600px;z-index:2;pointer-events:none;'
                    f'-webkit-mask-image:radial-gradient(ellipse 72% 66% at 62% 46%,#000 30%,transparent 86%);'
                    f'mask-image:radial-gradient(ellipse 72% 66% at 62% 46%,#000 30%,transparent 86%);">'
                    f'<img src="{amb_entry["uri"]}" alt="氛围景深" style="width:100%;height:100%;object-fit:cover;filter:blur(5px) brightness(0.86);opacity:0.65;"></div>'
                )

        # 图9 Carnival Ribbon Weaving vs Architectural Vertical Spine
        spine_pad_left = pad_x
        deco_html = ""
        if is_carnival:
            deco_html = (
                '<svg style="position:absolute;inset:0;width:100%;height:100%;z-index:4;pointer-events:none;" viewBox="0 0 1080 1920" fill="none">'
                f'<path d="M 940 240 C 1050 430, 890 560, 720 620 C 520 690, 95 660, 56 910 C 18 1150, 270 1290, 540 1350 C 810 1410, 1020 1380, 995 1590" stroke="{acc}" stroke-width="14" stroke-linecap="round" stroke-opacity="0.38"/>'
                f'<path d="M 972 268 C 1065 455, 915 585, 745 645 C 545 715, 120 685, 82 935 C 44 1175, 295 1315, 565 1375 C 835 1435, 1040 1405, 1018 1615" stroke="{acc2}" stroke-width="7" stroke-linecap="round" stroke-opacity="0.42"/>'
                "</svg>"
            )
        elif btype == "timeline_spine_list":
            deco_html = f'<div style="position:absolute;left:{pad_x + 44}px;top:455px;bottom:88px;width:3px;background:linear-gradient(180deg,{acc} 0%,{acc}44 85%);z-index:6;"></div>'
        else:
            spine_pad_left = pad_x + 48
            deco_html = (
                f'<div style="position:absolute;left:{pad_x + 8}px;top:{pad_y}px;bottom:{pad_y}px;width:3px;background:{acc};z-index:6;"></div>'
                f'<div style="position:absolute;left:{pad_x}px;top:176px;width:19px;height:19px;border-radius:50%;background:{acc};border:4px solid {bg_hex};z-index:7;"></div>'
                f'<div style="position:absolute;left:{pad_x}px;top:{int(H*0.46)}px;width:19px;height:19px;border-radius:50%;background:{acc};border:4px solid {bg_hex};z-index:7;"></div>'
            )

        h1_px = _calc_headline_px(h_lines, fpack["h1_base"], W - spine_pad_left - pad_x, aspect, h_style, scale=h_scale)
        h1_html = _render_headline_html(h_lines, h_style, h1_px, h1_color, acc, acc2)
        pill_html = f'<div class="autofit-1line" style="display:inline-block;background:{acc};color:{"#111" if is_dark else "#FFF"};font-size:25px;font-weight:800;padding:8px 24px;border-radius:999px;margin-bottom:22px;white-space:nowrap;">{_esc(pill_raw)}</div>' if pill_raw else ""
        mega_html = f'<div style="font-family:var(--font-numeric);font-size:192px;font-weight:700;line-height:0.94;color:{acc};margin:14px 0 10px;">{_esc(mega_stat)}</div>' if mega_stat else ""
        sub_html = f'<p style="margin-top:18px;font-family:{fpack["sub_font"]};font-weight:{fpack["sub_weight"]};font-size:35px;line-height:1.48;color:{muted};">{_esc(sub_raw)}</p>' if sub_raw else ""

        block_html = _render_component_block(third_eye, pal, fpack, work_dir, compact=False)
        foot_html = _render_footer_dock(third_eye.get("footer") or {}, pal, work_dir, compact=False)
        # 图1 Vertical Rhythm Fix: give breathing space below subtitle when architectural line-art!
        base_mid_margin = "margin-top:92px;margin-bottom:auto;" if (hero_meta and hero_meta.get("carrier") == "native_line_art") else "margin:auto 0;"
        mid_margin = base_mid_margin + block_shift_css

        custom_css = f"""
        .poster-canvas {{ width:{W}px; height:{H}px; background:{bg_hex}; color:{ink}; font-family:{fpack['body_font']}; }}
        .main-title {{ font-family:{fpack['h1_font']}; font-weight:{fpack['h1_weight']}; line-height:1.14; letter-spacing:{fpack['letter_spacing']}; }}
        {hero_css}
        """
        body = f"""
        <div class="poster-canvas">
          <div class="{grain_cls}"></div>
          {hero_html}
          {ambient_html}
          {deco_html}
          <div style="position:relative;z-index:12;height:100%;padding:{pad_y}px {pad_x}px {pad_y}px {spine_pad_left}px;display:flex;flex-direction:column;justify-content:space-between;">
            <div>
              {header_html}
              <section style="margin-top:32px;">{pill_html}{h1_html}{mega_html}{sub_html}</section>
            </div>
            <section style="{mid_margin}">{block_html}</section>
            {foot_html}
          </div>
        </div>
        """

    # =========================================================================
    # Branch 4: Default S2_asymmetric_2_1 (Golden 2/3 : 1/3 Split + Portrait Arch + Secondary Grey-Mute)
    # =========================================================================
    else:
        portrait_cfg = second_eye.get("portrait") or {}
        has_portrait = bool(portrait_cfg.get("file"))
        avail_title_w = int(W * 0.50) if has_portrait else (W - pad_x * 2)
        h1_px = _calc_headline_px(h_lines, fpack["h1_base"], avail_title_w, aspect, "clean_left", scale=h_scale)
        h1_html = _render_headline_html(h_lines, "clean_left", h1_px, h1_color, acc, acc2)

        est_title_bottom = pad_y + 70 + (55 if pill_raw else 0) + (165 if mega_stat else 0) + len(h_lines) * int(h1_px * 1.16) + (75 if sub_raw else 0)
        hero_css, hero_html = _smart_frame_hero_css(hero_meta, W, H, skeleton, est_title_bottom, bg_hex, is_dark, hero_ox, hero_oy)

        # Dual-Mode Speaker Portrait Widget + Non-Colliding Corner Watermark (图5 Verified!)
        portrait_html = ""
        wm_raw = str(backdrop_cfg.get("corner_watermark") or "").strip()
        if has_portrait:
            p_info = prepare_portrait(portrait_cfg["file"], work_dir)
            wm_html = (
                f'<div class="bleed-watermark" style="position:absolute;right:54px;top:128px;z-index:3;'
                f'font-family:var(--font-numeric);font-size:134px;font-weight:700;color:transparent;'
                f'-webkit-text-stroke:2.5px {acc}4D;pointer-events:none;white-space:nowrap;">{_esc(wm_raw)}</div>'
                if wm_raw
                else ""
            )
            p_name = _esc(portrait_cfg.get("name"))
            p_title = _esc(portrait_cfg.get("title"))
            badge_top = int(H * 0.565)
            arch_h = int(H * 0.425)
            arch_top = badge_top - arch_h + 36
            if p_info["mode"] == "cutout":
                portrait_html = (
                    f'{wm_html}'
                    f'<div style="position:absolute;right:78px;top:{arch_top + 24}px;width:380px;height:{arch_h - 24}px;background:{acc};border-radius:190px 190px 0 0;z-index:4;"></div>'
                    f'<img src="{p_info["uri"]}" alt="{p_name}" style="position:absolute;right:46px;top:{arch_top - 16}px;width:448px;height:{arch_h + 20}px;object-fit:contain;object-position:bottom center;z-index:6;">'
                )
            else:
                p_pos = p_info.get("object_position", "center 15%")
                portrait_html = (
                    f'{wm_html}'
                    f'<div style="position:absolute;right:58px;top:{arch_top - 16}px;width:396px;height:{arch_h}px;border:2.5px solid {acc}66;border-radius:198px 198px 18px 18px;z-index:3;"></div>'
                    f'<div style="position:absolute;right:80px;top:{arch_top}px;width:388px;height:{arch_h - 10}px;border-radius:194px 194px 18px 18px;overflow:hidden;z-index:5;border:6px solid {bg_hex};box-shadow:0 18px 40px rgba(0,0,0,0.15);">'
                    f'<img src="{p_info["uri"]}" alt="{p_name}" style="width:100%;height:100%;object-fit:cover;object-position:{p_pos};"></div>'
                )
            if p_name:
                portrait_html += (
                    f'<div style="position:absolute;right:64px;top:{badge_top}px;z-index:10;background:#1F1916;color:#FAF6F0;'
                    f'padding:14px 28px;border-radius:8px;border-left:5px solid {acc};box-shadow:0 10px 24px rgba(0,0,0,0.18);white-space:nowrap;">'
                    f'<strong style="font-size:38px;font-weight:800;color:#F5C396;margin-right:12px;">{p_name}</strong>'
                    f'<span style="font-size:25px;color:#E2D9CE;">{p_title}</span></div>'
                )
        elif wm_raw:
            portrait_html = (
                f'<div class="bleed-watermark" style="position:absolute;right:56px;top:{int(H*0.50)}px;z-index:3;'
                f'font-family:var(--font-numeric);font-size:186px;font-weight:700;color:{acc}1C;pointer-events:none;white-space:nowrap;">{_esc(wm_raw)}</div>'
            )

        pill_html = f'<div class="autofit-1line" style="display:inline-block;background:{acc};color:{"#111" if is_dark else "#FFF"};font-size:25px;font-weight:800;padding:8px 22px;border-radius:6px;margin-bottom:24px;white-space:nowrap;">{_esc(pill_raw)}</div>' if pill_raw else ""
        mega_html = f'<div style="font-family:var(--font-numeric);font-size:162px;font-weight:700;line-height:0.90;color:{acc};margin-bottom:8px;">{_esc(mega_stat)}</div>' if mega_stat else ""
        sub_html = f'<p style="margin-top:20px;font-family:{fpack["sub_font"]};font-weight:{fpack["sub_weight"]};font-size:{31 if compact else 35}px;line-height:1.48;color:{muted};max-width:{avail_title_w}px;">{_esc(sub_raw)}</p>' if sub_raw else ""

        # Optional Cross-Boundary Tape / Divider (e.g. 07-A Amber Warning Tape!)
        cross_txt = str(second_eye.get("cross_banner") or "").strip()
        cross_html = ""
        if cross_txt:
            cross_html = (
                f'<div class="autofit-1line" style="background:{acc};color:#0B111D;margin:0 -{pad_x}px 22px;'
                f'padding:16px {pad_x}px;font-size:27px;font-weight:900;letter-spacing:0.06em;display:flex;justify-content:space-between;white-space:nowrap;">'
                f'<span>{_esc(cross_txt)}</span><span style="font-family:var(--font-numeric);">MANDATORY</span></div>'
            )

        # Secondary lower zone grey-muting (`pal["surface_muted"]`) for non-line-art splits!
        use_muted_tray = not (hero_meta and hero_meta.get("carrier") in ("native_line_art", "tactile_still_life"))
        lower_bg_div = (
            f'<div style="position:absolute;left:0;right:0;bottom:0;height:{int(H*0.39)}px;background:{pal["surface_muted"]};z-index:2;'
            f'mask-image:linear-gradient(180deg,transparent 0%,#000 16%);-webkit-mask-image:linear-gradient(180deg,transparent 0%,#000 16%);"></div>'
            if use_muted_tray
            else ""
        )

        block_html = _render_component_block(third_eye, pal, fpack, work_dir, compact=compact)
        foot_html = _render_footer_dock(third_eye.get("footer") or {}, pal, work_dir, compact=compact)

        custom_css = f"""
        .poster-canvas {{ width:{W}px; height:{H}px; background:{bg_hex}; color:{ink}; font-family:{fpack['body_font']}; }}
        .main-title {{ font-family:{fpack['h1_font']}; font-weight:{fpack['h1_weight']}; line-height:1.15; letter-spacing:{fpack['letter_spacing']}; }}
        {hero_css}
        """
        body = f"""
        <div class="poster-canvas">
          <div class="{grain_cls}"></div>
          {hero_html}
          {lower_bg_div}
          {portrait_html}
          <div style="position:relative;z-index:12;height:100%;padding:{pad_y}px {pad_x}px;display:flex;flex-direction:column;justify-content:space-between;">
            <div>
              {header_html}
              <section style="margin-top:{24 if (mega_stat or compact) else 56}px;max-width:{avail_title_w}px;">
                {pill_html}{mega_html}{h1_html}{sub_html}
              </section>
            </div>
            <div style="margin-top:auto;display:flex;flex-direction:column;gap:20px;">
              {cross_html}
              <div style="{block_shift_css}">{block_html}</div>
              {foot_html}
            </div>
          </div>
        </div>
        """

    full_html = (
        "<!DOCTYPE html>\n<html lang=\"zh-CN\">\n<head>\n<meta charset=\"UTF-8\">\n"
        f"<title>{_esc(' '.join(h_lines))}</title>\n<style>\n"
        f"{font_css}\n"
        "* { box-sizing:border-box; margin:0; padding:0; }\n"
        "html, body { margin:0; padding:0; background:transparent; -webkit-font-smoothing:antialiased; }\n"
        ".poster-canvas { position:relative; overflow:hidden; display:block; }\n"
        "img { display:block; }\n"
        f"{get_tactile_grain_css()}\n"
        f"{custom_css}\n"
        "</style>\n</head>\n<body>\n"
        f"{body}\n"
        "</body>\n</html>\n"
    )
    dst_html.write_text(full_html, encoding="utf-8")
    return {
        "html_file": str(dst_html),
        "aspect": aspect,
        "width": W,
        "height": H,
        "skeleton_used": skeleton,
        "font_pack": fpack_id,
        "mood_used": pal.get("id", "custom"),
    }


def compile_from_json_file(spec_file: str | Path, out_html: str | Path) -> dict[str, Any]:
    sf = Path(spec_file).resolve()
    spec = json.loads(sf.read_text(encoding="utf-8"))
    return compile_poster_html(spec, out_html)
