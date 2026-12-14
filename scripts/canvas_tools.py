#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Atomic CLI Toolbox for `byd-poster-maker-v2` (Canvas Path).
Exposes deterministic offline primitives (palette, local font CSS, offline SVG QR,
opt-in brand VI, and curated hero catalog) so the agent can compose flexible,
self-contained HTML/CSS posters without rigid JSON slot constraints.
"""
import argparse
import collections
import json
import shutil
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from brand_vi import get_brand_logo_data_uri, get_brand_palette, list_available_brands
from color_extractor import (
    detect_safe_text_zone,
    extract_palette_from_image,
    format_palette_css_vars,
    get_mood_palette,
    list_mood_palettes,
    recommend_mood_for_palette,
)
from font_loader import get_local_font_css
from make_qrcode import generate_qr_svg
from procedural_graphics import (
    CHART_TYPES,
    HERO_STYLES,
    render_chart_svg,
    render_procedural_hero,
)

ROOT = Path(__file__).resolve().parents[1]
CURATED_DIR = ROOT / "assets" / "curated_heroes"
PICKERS_DIR = ROOT / "assets" / "pickers"
RECIPES_DIR = ROOT / "references" / "recipes"


def cmd_palette(args) -> None:
    t0 = time.perf_counter()
    hp = Path(args.hero_path).resolve()
    if not hp.exists():
        print(json.dumps({"error": f"Hero path not found: {hp}"}, ensure_ascii=False))
        sys.exit(1)
    pal = extract_palette_from_image(str(hp), force_mode=args.mode)
    zone = detect_safe_text_zone(str(hp))
    rec_mood = recommend_mood_for_palette(pal, scenario=args.scenario) if pal else None
    out = {
        "hero_uri": hp.as_uri(),
        "palette": pal,
        "css_vars": format_palette_css_vars(pal) if pal else "",
        "recommended_mood": rec_mood,
        "safe_text_zone": zone,
        "elapsedMs": int((time.perf_counter() - t0) * 1000),
    }
    print(json.dumps(out, ensure_ascii=False, indent=2))


def _resolve_picker_sheet(filename: str, copy_dir: str | None) -> str | None:
    src = (PICKERS_DIR / filename).resolve()
    if not src.exists():
        return None
    if copy_dir:
        dst_dir = Path(copy_dir).resolve()
        dst_dir.mkdir(parents=True, exist_ok=True)
        dst = dst_dir / filename
        shutil.copy2(src, dst)
        return str(dst)
    return str(src)


def cmd_mood_palette(args) -> None:
    if args.list or not args.mood_id:
        out = {"count": 12, "palettes": list_mood_palettes()}
        sp = _resolve_picker_sheet("palettes_sheet.jpg", args.copy_sheet)
        if sp:
            out["sheet_path"] = sp
        print(json.dumps(out, ensure_ascii=False, indent=2))
        return
    p = get_mood_palette(args.mood_id)
    if not p:
        print(json.dumps({"error": f"Unknown mood palette: {args.mood_id}", "available": [m["id"] for m in list_mood_palettes()]}, ensure_ascii=False))
        sys.exit(1)
    print(json.dumps(p, ensure_ascii=False, indent=2))


def cmd_list_recipes(args) -> None:
    idx_file = RECIPES_DIR / "index.json"
    if not idx_file.exists():
        print(json.dumps({"count": 0, "recipes": []}, ensure_ascii=False))
        return
    items = json.loads(idx_file.read_text(encoding="utf-8"))
    if args.get:
        key = args.get.strip().lower()
        hit = next((it for it in items if key == it["id"].lower() or key in it["id"].lower()), None)
        if not hit:
            print(json.dumps({"error": f"Unknown recipe: {args.get}", "available": [it["id"] for it in items]}, ensure_ascii=False))
            sys.exit(1)
        rf = (RECIPES_DIR / hit["file"]).resolve()
        print(rf.read_text(encoding="utf-8"))
        return
    out_rows = []
    for it in items:
        row = dict(it)
        row["path"] = str((RECIPES_DIR / it["file"]).resolve())
        out_rows.append(row)
    out = {"count": len(out_rows), "recipes": out_rows}
    sp = _resolve_picker_sheet("recipes_sheet.jpg", args.copy_sheet)
    if sp:
        out["sheet_path"] = sp
    print(json.dumps(out, ensure_ascii=False, indent=2))


def cmd_portrait_cutout(args) -> None:
    """
    Pure Pillow offline studio-background removal for lecturer/speaker portraits:
    - Detects whether top-left/top-right corners share a uniform studio background
      (white, light gray, or solid blue ID backdrop)
    - Flood-fills border-connected background pixels to transparent alpha with soft 1px feather
    - Safely preserves original photo if background is complex/non-uniform
    """
    t0 = time.perf_counter()
    from PIL import Image, ImageFilter

    src = Path(args.input).resolve()
    if not src.exists():
        print(json.dumps({"error": f"Portrait not found: {src}"}, ensure_ascii=False))
        sys.exit(1)

    dst = Path(args.output).resolve()
    dst.parent.mkdir(parents=True, exist_ok=True)
    tol = int(args.tolerance)

    with Image.open(src) as raw:
        rgba = raw.convert("RGBA")
        # Resize very large portraits to max 1000px side for fast <60ms flood-fill
        if max(rgba.size) > 1000:
            rgba.thumbnail((1000, 1000), Image.Resampling.LANCZOS)
        w, h = rgba.size
        px = rgba.load()

        c1 = px[min(4, w - 1), min(4, h - 1)][:3]
        c2 = px[max(0, w - 5), min(4, h - 1)][:3]
        c3 = px[min(4, w - 1), min(h // 3, h - 1)][:3]
        c4 = px[max(0, w - 5), min(h // 3, h - 1)][:3]
        corner_spread = max(
            abs(a[0] - b[0]) + abs(a[1] - b[1]) + abs(a[2] - b[2])
            for a in (c1, c2, c3, c4) for b in (c1, c2, c3, c4)
        )
        bg_rgb = tuple(int(round(sum(c[i] for c in (c1, c2, c3, c4)) / 4.0)) for i in range(3))

        cutout_applied = False
        if corner_spread <= tol * 1.6:
            visited = [[False] * w for _ in range(h)]
            bg_mask = [[False] * w for _ in range(h)]
            q = collections.deque()
            for xx in range(w):
                q.append((xx, 0))
                q.append((xx, h - 1))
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
                if abs(r - bg_rgb[0]) + abs(g - bg_rgb[1]) + abs(b - bg_rgb[2]) <= tol:
                    bg_mask[cy][cx] = True
                    removed += 1
                    q.append((cx + 1, cy))
                    q.append((cx - 1, cy))
                    q.append((cx, cy + 1))
                    q.append((cx, cy - 1))

            ratio = removed / max(1, w * h)
            # Only apply if removed background is a sensible studio backdrop (8%..78% of frame)
            if 0.08 <= ratio <= 0.78:
                alpha = Image.new("L", (w, h), 255)
                apx = alpha.load()
                for yy in range(h):
                    for xx in range(w):
                        if bg_mask[yy][xx]:
                            apx[xx, yy] = 0
                alpha = alpha.filter(ImageFilter.GaussianBlur(radius=1.0))
                rgba.putalpha(alpha)
                cutout_applied = True

        rgba.save(dst, format="PNG", optimize=True)
        out = {
            "output": str(dst),
            "width": w,
            "height": h,
            "cutout_applied": cutout_applied,
            "bg_rgb": list(bg_rgb),
            "elapsedMs": int((time.perf_counter() - t0) * 1000),
        }
    print(json.dumps(out, ensure_ascii=False, indent=2))


def cmd_font_css(_args) -> None:
    print(get_local_font_css())


def cmd_qrcode(args) -> None:
    svg = generate_qr_svg(args.url, fg=args.fg, bg=args.bg, border=2)
    print(svg)


def cmd_brand(args) -> None:
    pal = get_brand_palette(args.brand_id, dark=args.dark)
    uri, entry = get_brand_logo_data_uri(args.brand_id, dark_bg=args.dark)
    if not pal and not entry:
        print(json.dumps({
            "error": f"Unknown brand: {args.brand_id}",
            "available": list_available_brands(),
        }, ensure_ascii=False))
        sys.exit(1)
    out = {
        "brand_id": (entry or {}).get("id", args.brand_id),
        "name": (entry or {}).get("name", args.brand_id),
        "palette": pal,
        "logo_data_uri": uri,
        "logo_height_px": (entry or {}).get("logo_height_px", 30),
    }
    print(json.dumps(out, ensure_ascii=False, indent=2))


def cmd_list_heroes(args) -> None:
    mf = json.loads((CURATED_DIR / "manifest.json").read_text(encoding="utf-8"))
    heroes = mf.get("heroes", [])
    if args.scenario:
        heroes = [h for h in heroes if h.get("scenario") == args.scenario]
    rows = []
    for h in heroes:
        fpath = (CURATED_DIR / h["file"]).resolve()
        row = {
            "id": h.get("id"),
            "scenario": h.get("scenario"),
            "tone": h.get("tone"),
            "style_tag": h.get("style_tag") or h.get("label") or "",
            "path": str(fpath),
        }
        if args.include_uri:
            row["uri"] = fpath.as_uri()
        rows.append(row)

    result = {"count": len(rows), "heroes": rows}
    if args.scenario:
        sheet_src = (CURATED_DIR / args.scenario / "heroes_sheet.jpg").resolve()
        if sheet_src.exists():
            if args.copy_sheet:
                dst_dir = Path(args.copy_sheet).resolve()
                dst_dir.mkdir(parents=True, exist_ok=True)
                sheet_dst = dst_dir / f"{args.scenario}_heroes_sheet.jpg"
                shutil.copy2(sheet_src, sheet_dst)
                result["sheet_path"] = str(sheet_dst)
            else:
                result["sheet_path"] = str(sheet_src)
    print(json.dumps(result, ensure_ascii=False, indent=2))


def cmd_clean_image(args) -> None:
    """
    Offline post-processor for AI-generated prize/product icons or photos:
    - Masks or trims bottom-right corner watermark strip (common in text2img-drawer)
    - Optionally normalizes near-white background to pure #FFFFFF
    - Optionally centers onto a clean square canvas (e.g. 640x640) for uniform prize grids
    """
    t0 = time.perf_counter()
    from PIL import Image, ImageDraw

    src = Path(args.input).resolve()
    if not src.exists():
        print(json.dumps({"error": f"Input image not found: {src}"}, ensure_ascii=False))
        sys.exit(1)

    dst = Path(args.output).resolve()
    dst.parent.mkdir(parents=True, exist_ok=True)

    with Image.open(src) as raw:
        im = raw.convert("RGB")
        w, h = im.size

        # Sample background color from top-left and top-right corners
        samples = [
            im.getpixel((min(6, w - 1), min(6, h - 1))),
            im.getpixel((max(0, w - 7), min(6, h - 1))),
            im.getpixel((min(6, w - 1), max(0, h - 7))),
        ]
        bg_rgb = tuple(int(round(sum(s[i] for s in samples) / len(samples))) for i in range(3))
        is_light_bg = all(c >= 225 for c in bg_rgb)

        if args.trim_bottom > 0:
            cut_h = max(1, int(h * (1.0 - args.trim_bottom)))
            im = im.crop((0, 0, w, cut_h))
            w, h = im.size
        elif args.mask_watermark:
            # Cover bottom-right watermark region (32% width x 11% height) with sampled corner color
            fill_col = (255, 255, 255) if (args.white_bg and is_light_bg) else bg_rgb
            mw = max(1, int(w * 0.32))
            mh = max(1, int(h * 0.11))
            draw = ImageDraw.Draw(im)
            draw.rectangle((w - mw, h - mh, w, h), fill=fill_col)

        if args.white_bg and is_light_bg:
            # Lift near-white background pixels cleanly to pure white
            px = im.load()
            for yy in range(h):
                for xx in range(w):
                    r, g, b = px[xx, yy]
                    if r >= 238 and g >= 238 and b >= 238:
                        px[xx, yy] = (255, 255, 255)

        if args.size and args.size > 0:
            target = args.size
            pad = int(target * 0.06)
            inner = max(1, target - pad * 2)
            im.thumbnail((inner, inner), Image.Resampling.LANCZOS)
            canvas_bg = (255, 255, 255) if (args.white_bg or is_light_bg) else bg_rgb
            sq = Image.new("RGB", (target, target), canvas_bg)
            ox = (target - im.width) // 2
            oy = (target - im.height) // 2
            sq.paste(im, (ox, oy))
            im = sq

        ext = dst.suffix.lower()
        if ext in (".jpg", ".jpeg"):
            im.save(dst, format="JPEG", quality=92, optimize=True)
        else:
            im.save(dst, format="PNG", optimize=True)

        out = {
            "output": str(dst),
            "width": im.width,
            "height": im.height,
            "is_light_bg": is_light_bg,
            "elapsedMs": int((time.perf_counter() - t0) * 1000),
        }
    print(json.dumps(out, ensure_ascii=False, indent=2))


def cmd_chart(args) -> None:
    t0 = time.perf_counter()
    raw_data = args.data
    data_path = Path(raw_data)
    if data_path.exists() and data_path.is_file():
        items = json.loads(data_path.read_text(encoding="utf-8"))
    else:
        items = json.loads(raw_data)
    if isinstance(items, dict) and "items" in items:
        items = items["items"]
    svg = render_chart_svg(
        args.type,
        items,
        title=args.title or "",
        center_value=args.center_value or "",
        unit=args.unit if args.unit is not None else "%",
        mood=args.mood,
        accent=args.accent,
        dark=True if args.dark else (False if args.light else None),
        width=args.width,
        uid_prefix=args.uid or "pc",
    )
    if args.output:
        dst = Path(args.output).resolve()
        dst.parent.mkdir(parents=True, exist_ok=True)
        dst.write_text(svg, encoding="utf-8")
        print(json.dumps({
            "output": str(dst),
            "type": args.type,
            "items": len(items),
            "bytes": len(svg.encode("utf-8")),
            "elapsedMs": int((time.perf_counter() - t0) * 1000),
        }, ensure_ascii=False, indent=2))
    else:
        print(svg)


def cmd_gen_hero(args) -> None:
    res = render_procedural_hero(
        args.output,
        style=args.style,
        mood=args.mood,
        aspect=args.aspect,
        safe_zone=args.safe_zone,
        accent=args.accent,
        bg=args.bg,
        dark=True if args.dark else (False if args.light else None),
        seed=args.seed,
    )
    print(json.dumps(res, ensure_ascii=False, indent=2))


def main() -> None:
    parser = argparse.ArgumentParser(description="Atomic Offline Primitives for BYD Poster Maker v3")
    sub = parser.add_subparsers(dest="cmd", required=True)

    p_pal = sub.add_parser("palette", help="Extract WCAG palette, CSS vars, mood recommendation & safe text zone")
    p_pal.add_argument("hero_path", help="Local path to hero image")
    p_pal.add_argument("--mode", choices=["light", "dark"], default=None)
    p_pal.add_argument("--scenario", default=None, help="Optional scenario id to refine mood recommendation")
    p_pal.set_defaults(func=cmd_palette)

    p_mood = sub.add_parser("mood-palette", help="List or fetch 12 curated WCAG-AA mood palettes (7 crisp + 2 warm + 3 dark)")
    p_mood.add_argument("mood_id", nargs="?", default=None, help="Mood palette ID (e.g. 02_glacier_blue)")
    p_mood.add_argument("--list", action="store_true", help="List all 12 mood palettes")
    p_mood.add_argument("--copy-sheet", default=None, help="Copy palettes_sheet.jpg into workspace dir for 0s user selection")
    p_mood.set_defaults(func=cmd_mood_palette)

    p_rec = sub.add_parser("list-recipes", help="List or fetch 12 decoupled CSS visual recipes (references/recipes/)")
    p_rec.add_argument("--get", default=None, help="Print full CSS/HTML snippet for a single recipe ID")
    p_rec.add_argument("--copy-sheet", default=None, help="Copy recipes_sheet.jpg into workspace dir for 0s user selection")
    p_rec.set_defaults(func=cmd_list_recipes)

    p_pc = sub.add_parser("portrait-cutout", help="Offline Pillow studio-bg removal for breakout lecturer portraits")
    p_pc.add_argument("input", help="Source portrait image path")
    p_pc.add_argument("output", help="Output transparent PNG path")
    p_pc.add_argument("--tolerance", type=int, default=45, help="RGB Manhattan tolerance for studio backdrop (default: 45)")
    p_pc.set_defaults(func=cmd_portrait_cutout)

    p_font = sub.add_parser("font-css", help="Output local WOFF2 @font-face CSS and font variables")
    p_font.set_defaults(func=cmd_font_css)

    p_qr = sub.add_parser("qrcode", help="Generate offline inline SVG QR code for a URL")
    p_qr.add_argument("url", help="Target URL to encode")
    p_qr.add_argument("--fg", default="#0B1320")
    p_qr.add_argument("--bg", default="#FFFFFF")
    p_qr.set_defaults(func=cmd_qrcode)

    p_brand = sub.add_parser("brand", help="Get opt-in brand VI palette and URL-encoded SVG logo URI")
    p_brand.add_argument("brand_id", help="Brand ID or alias (byd, denza, yangwang, fangchengbao, findreams, dynasty, ocean)")
    p_brand.add_argument("--dark", action="store_true", help="Return dark-background logo and palette")
    p_brand.set_defaults(func=cmd_brand)

    p_ls = sub.add_parser("list-heroes", help="List curated offline text-free hero images")
    p_ls.add_argument("--scenario", default=None, help="Filter by scenario id (e.g. 05_training_promo)")
    p_ls.add_argument("--copy-sheet", default=None, help="Copy scenario heroes_sheet.jpg into this workspace dir for sandbox read_image")
    p_ls.add_argument("--include-uri", action="store_true", help="Also include file:/// URI for each hero")
    p_ls.set_defaults(func=cmd_list_heroes)

    p_cl = sub.add_parser("clean-image", help="Clean AI-generated image (mask corner watermark, white-bg normalize, square resize)")
    p_cl.add_argument("input", help="Source image path")
    p_cl.add_argument("output", help="Cleaned output image path")
    p_cl.add_argument("--size", type=int, default=640, help="Square canvas size in px (0 to keep original size; default: 640)")
    p_cl.add_argument("--mask-watermark", action="store_true", default=True, help="Mask bottom-right AI watermark region (default: True)")
    p_cl.add_argument("--no-mask-watermark", dest="mask_watermark", action="store_false", help="Disable bottom-right watermark masking")
    p_cl.add_argument("--trim-bottom", type=float, default=0.0, help="Optional bottom strip ratio to crop instead of masking (e.g. 0.08)")
    p_cl.add_argument("--white-bg", action="store_true", help="Normalize near-white backgrounds to pure #FFFFFF")
    p_cl.set_defaults(func=cmd_clean_image)

    p_ch = sub.add_parser("chart", help="Render offline precision vector SVG data chart (donut/bar/kpi/radar)")
    p_ch.add_argument("--type", choices=list(CHART_TYPES), required=True, help="Chart type: donut, bar, kpi, radar")
    p_ch.add_argument("--data", required=True, help="JSON array string or JSON file path of [{label, value, sub?, color?}]")
    p_ch.add_argument("--title", default="", help="Optional chart / center title")
    p_ch.add_argument("--center-value", default="", help="Optional center callout value for donut chart")
    p_ch.add_argument("--unit", default="%", help="Value suffix unit (default: %%, pass '' for plain numbers)")
    p_ch.add_argument("--mood", default=None, help="Curated mood palette ID (e.g. 02_glacier_blue)")
    p_ch.add_argument("--accent", default=None, help="Optional hex accent color override (e.g. #165DFF)")
    p_ch.add_argument("--dark", action="store_true", help="Force dark canvas styling")
    p_ch.add_argument("--light", action="store_true", help="Force light canvas styling")
    p_ch.add_argument("--width", type=int, default=920, help="SVG logical viewBox width (default: 920)")
    p_ch.add_argument("--uid", default="pc", help="Unique SVG defs ID prefix when embedding multiple charts")
    p_ch.add_argument("--output", "-o", default=None, help="Optional output .svg path (prints inline SVG to stdout if omitted)")
    p_ch.set_defaults(func=cmd_chart)

    p_gh = sub.add_parser("gen-hero", help="Generate offline procedural studio hero backdrop PNG/JPG (<250ms)")
    p_gh.add_argument("output", help="Output image path (.png or .jpg)")
    p_gh.add_argument("--style", choices=list(HERO_STYLES), default="aurora_silk", help="Procedural backdrop style")
    p_gh.add_argument("--mood", default=None, help="Curated mood palette ID (e.g. 02_glacier_blue)")
    p_gh.add_argument("--aspect", default="9:16", help="Canvas aspect (9:16, 3:4, 16:9, 1:1, 2.35:1, or WxH)")
    p_gh.add_argument("--safe-zone", choices=["bottom", "top", "left", "right", "none"], default=None, help="Clean typography safe zone")
    p_gh.add_argument("--accent", default=None, help="Optional custom accent hex")
    p_gh.add_argument("--bg", default=None, help="Optional custom background hex")
    p_gh.add_argument("--dark", action="store_true", help="Force dark theme")
    p_gh.add_argument("--light", action="store_true", help="Force light theme")
    p_gh.add_argument("--seed", type=int, default=42, help="Deterministic layout seed (default: 42)")
    p_gh.set_defaults(func=cmd_gen_hero)

    args = parser.parse_args()
    args.func(args)


if __name__ == "__main__":
    main()
