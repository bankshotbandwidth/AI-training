#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Module 6: Unified One-Step CLI Entrypoint (`poster_cli.py`) for `byd-poster-maker-v5`.
Commands:
  - `build <spec.json> <poster_final.png> [--jpg]` : One-step <3s pipeline (media taming -> compile draft_v1.html -> in-memory Auto-Fit -> @2x render & referee)
  - `render-html <draft_vN.html> <poster_final.png> [--jpg]` : Escape-hatch re-renderer for custom Turn-2+ HTML edits
  - `search-heroes --scene <id> [--context "..."] [--tone light|dark]` : <5ms semantic-safe Top-8 hero retriever
  - `inspect-media <file>` : Pre-inspect a user-uploaded portrait or custom backdrop
  - `pickers --copy-to <dir>` : Copy visual mood/skeleton sheets on demand (only when user asks to browse styles)
  - `brand <brand_id> [--dark]` : Opt-in corporate Brand VI lookup
"""
from __future__ import annotations

import argparse
import json
import shutil
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from brand_vi import get_brand_logo_data_uri, get_brand_palette, list_available_brands
from catalog_search import search_heroes
from compile_poster import compile_from_json_file
from media_pipeline import analyze_custom_backdrop, list_mood_palettes, prepare_portrait
from render_referee import render_and_referee

ROOT_DIR = Path(__file__).resolve().parents[1]
PICKERS_DIR = ROOT_DIR / "assets" / "pickers"


def cmd_build(args) -> None:
    t0 = time.perf_counter()
    sf = Path(args.spec).resolve()
    if not sf.exists():
        print(json.dumps({"error": f"Spec file not found: {sf}"}, ensure_ascii=False))
        sys.exit(1)

    pf = Path(args.out_png).resolve()
    html_out = Path(args.html).resolve() if args.html else (pf.parent / "draft_v1.html")

    comp = compile_from_json_file(sf, html_out)
    rep = render_and_referee(
        html_out,
        pf,
        scale=args.scale,
        auto_long=not args.no_auto_long,
        export_jpg=args.jpg,
    )
    out = {
        "status": "ok" if rep.get("pass") else "error",
        "compiled": comp,
        "render": rep,
        "totalElapsedMs": int((time.perf_counter() - t0) * 1000),
    }
    print(json.dumps(out, ensure_ascii=False, indent=2))
    if not rep.get("pass"):
        sys.exit(2)


def cmd_render_html(args) -> None:
    hf = Path(args.html).resolve()
    if not hf.exists():
        print(json.dumps({"error": f"HTML file not found: {hf}"}, ensure_ascii=False))
        sys.exit(1)
    rep = render_and_referee(
        hf,
        Path(args.out_png).resolve(),
        scale=args.scale,
        auto_long=not args.no_auto_long,
        export_jpg=args.jpg,
    )
    print(json.dumps(rep, ensure_ascii=False, indent=2))
    if not rep.get("pass"):
        sys.exit(2)


def cmd_search_heroes(args) -> None:
    hits = search_heroes(
        scene=args.scene,
        context=args.context or "",
        tone=args.tone,
        carrier=args.carrier,
        top_k=args.top_k,
        aspect=args.aspect,
        has_portrait=bool(getattr(args, "has_portrait", False)),
    )
    print(json.dumps({"count": len(hits), "candidates": hits}, ensure_ascii=False, indent=2))


def cmd_inspect_media(args) -> None:
    target = Path(args.file).resolve()
    if not target.exists():
        print(json.dumps({"error": f"File not found: {target}"}, ensure_ascii=False))
        sys.exit(1)
    if args.kind == "portrait":
        out_dir = Path(args.out_dir).resolve() if args.out_dir else (target.parent / "_media_cache")
        res = prepare_portrait(target, out_dir)
    else:
        res = analyze_custom_backdrop(target)
    print(json.dumps(res, ensure_ascii=False, indent=2))


def cmd_pickers(args) -> None:
    copied = {}
    if args.copy_to:
        dst_dir = Path(args.copy_to).resolve()
        dst_dir.mkdir(parents=True, exist_ok=True)
        for fname in ("recipes_sheet.jpg", "palettes_sheet.jpg"):
            src = PICKERS_DIR / fname
            if src.exists():
                dst = dst_dir / fname
                shutil.copy2(src, dst)
                copied[fname] = str(dst)
    print(json.dumps({"copied": copied, "moods": list_mood_palettes()}, ensure_ascii=False, indent=2))


def cmd_brand(args) -> None:
    pal = get_brand_palette(args.brand_id, dark=args.dark)
    uri, entry = get_brand_logo_data_uri(args.brand_id, dark_bg=args.dark)
    if not pal and not entry:
        print(json.dumps({"error": f"Unknown brand: {args.brand_id}", "available": list_available_brands()}, ensure_ascii=False))
        sys.exit(1)
    print(json.dumps({
        "brand_id": (entry or {}).get("id", args.brand_id),
        "name": (entry or {}).get("name", args.brand_id),
        "palette": pal,
        "logo_data_uri": uri,
    }, ensure_ascii=False, indent=2))


def main() -> None:
    parser = argparse.ArgumentParser(description="BYD Enterprise Poster Architect v5 CLI")
    sub = parser.add_subparsers(dest="cmd", required=True)

    p_b = sub.add_parser("build", help="Compile poster_spec.json + Auto-Fit + @2x Render in one step")
    p_b.add_argument("spec", help="Path to poster_spec.json")
    p_b.add_argument("out_png", help="Output PNG path (e.g. poster_final.png)")
    p_b.add_argument("--html", default="", help="Optional output HTML draft path (default: draft_v1.html)")
    p_b.add_argument("--scale", type=float, default=2.0)
    p_b.add_argument("--jpg", action="store_true", default=True, help="Export _share.jpg alongside PNG")
    p_b.add_argument("--no-auto-long", action="store_true")
    p_b.set_defaults(func=cmd_build)

    p_r = sub.add_parser("render-html", help="Escape-hatch HTML re-renderer with Auto-Fit & Referee")
    p_r.add_argument("html", help="Path to draft_vN.html")
    p_r.add_argument("out_png", help="Output PNG path")
    p_r.add_argument("--scale", type=float, default=2.0)
    p_r.add_argument("--jpg", action="store_true", default=True)
    p_r.add_argument("--no-auto-long", action="store_true")
    p_r.set_defaults(func=cmd_render_html)

    p_s = sub.add_parser("search-heroes", help="Semantic-safe Top-K hero lookup")
    p_s.add_argument("--scene", default="")
    p_s.add_argument("--aspect", choices=("9:16", "3:4", "1:1", "4:3", "16:9", "2.35:1"))
    p_s.add_argument("--context", default="")
    p_s.add_argument("--tone", choices=["light", "dark"], default=None)
    p_s.add_argument("--carrier", default="")
    p_s.add_argument("--has-portrait", action="store_true", help="Prefer soft ambient/open-right backdrops suitable for human portraits")
    p_s.add_argument("--top-k", type=int, default=8)
    p_s.set_defaults(func=cmd_search_heroes)

    p_m = sub.add_parser("inspect-media", help="Inspect user-uploaded portrait or custom backdrop")
    p_m.add_argument("file")
    p_m.add_argument("--kind", choices=["backdrop", "portrait"], default="backdrop")
    p_m.add_argument("--out-dir", default="")
    p_m.set_defaults(func=cmd_inspect_media)

    p_p = sub.add_parser("pickers", help="Copy optional style/palette picker sheets")
    p_p.add_argument("--copy-to", default="")
    p_p.set_defaults(func=cmd_pickers)

    p_br = sub.add_parser("brand", help="Opt-in Brand VI lookup")
    p_br.add_argument("brand_id")
    p_br.add_argument("--dark", action="store_true")
    p_br.set_defaults(func=cmd_brand)

    args = parser.parse_args()
    args.func(args)


if __name__ == "__main__":
    main()
