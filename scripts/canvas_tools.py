#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Atomic CLI Toolbox for `byd-poster-maker-v2` (Canvas Path).
Exposes deterministic offline primitives (palette, local font CSS, offline SVG QR,
opt-in brand VI, and curated hero catalog) so the agent can compose flexible,
self-contained HTML/CSS posters without rigid JSON slot constraints.
"""
import argparse
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from brand_vi import get_brand_logo_data_uri, get_brand_palette, list_available_brands
from color_extractor import detect_safe_text_zone, extract_palette_from_image
from font_loader import get_local_font_css
from make_qrcode import generate_qr_svg

ROOT = Path(__file__).resolve().parents[1]
CURATED_DIR = ROOT / "assets" / "curated_heroes"


def cmd_palette(args) -> None:
    hp = Path(args.hero_path).resolve()
    if not hp.exists():
        print(json.dumps({"error": f"Hero path not found: {hp}"}, ensure_ascii=False))
        sys.exit(1)
    pal = extract_palette_from_image(str(hp), force_mode=args.mode)
    zone = detect_safe_text_zone(str(hp))
    out = {
        "hero_uri": hp.as_uri(),
        "palette": pal,
        "safe_text_zone": zone,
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
        rows.append({
            "id": h.get("id"),
            "scenario": h.get("scenario"),
            "tone": h.get("tone"),
            "style_tag": h.get("style_tag") or h.get("label") or "",
            "path": str(fpath),
            "uri": fpath.as_uri(),
        })
    print(json.dumps({"count": len(rows), "heroes": rows}, ensure_ascii=False, indent=2))


def main() -> None:
    parser = argparse.ArgumentParser(description="Atomic Offline Primitives for BYD Poster Maker v2")
    sub = parser.add_subparsers(dest="cmd", required=True)

    p_pal = sub.add_parser("palette", help="Extract WCAG palette & safe text zone from a hero image")
    p_pal.add_argument("hero_path", help="Local path to hero image")
    p_pal.add_argument("--mode", choices=["light", "dark"], default=None)
    p_pal.set_defaults(func=cmd_palette)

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
    p_ls.set_defaults(func=cmd_list_heroes)

    args = parser.parse_args()
    args.func(args)


if __name__ == "__main__":
    main()
