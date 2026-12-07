#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
3-Variant Automatic Poster Generator & Side-by-Side Picker (Item 11).
Given a single poster brief JSON, automatically renders 3 genuinely distinct
composition archetypes (with offline auto-palette & quiet-zone detection),
runs 5D DOM + Chinese orphan-wrap inspection on each, and stitches them into
a numbered `variants_picker.png` for either user 1-click selection or VLM
pairwise winner selection.
"""
import argparse
import json
import sys
from pathlib import Path
from PIL import Image, ImageDraw, ImageFont

sys.path.insert(0, str(Path(__file__).resolve().parent))
from layout_archetypes import render_archetype_to_html, ARCHETYPES
from render_and_inspect import render_poster

SCENARIO_DEFAULT_TRIOS = {
    "01_external_recruitment": ["full_bleed_overlay", "editorial_magazine", "split_asymmetric"],
    "02_internal_recruitment": ["editorial_magazine", "mega_number", "split_asymmetric"],
    "03_event_agenda": ["editorial_magazine", "full_bleed_overlay", "split_asymmetric"],
    "04_invitation": ["vertical_oriental", "ceremonial_center", "full_bleed_overlay"],
    "05_training_promo": ["mega_number", "editorial_magazine", "split_asymmetric"],
    "06_product_launch": ["full_bleed_overlay", "mega_number", "diagonal_kinetic"],
    "07_security_compliance": ["mega_number", "split_asymmetric", "editorial_magazine"],
    "08_event_recruitment": ["diagonal_kinetic", "full_bleed_overlay", "mega_number"],
}

ARCH_LABELS = {
    "full_bleed_overlay": "整版出血大片压字",
    "editorial_magazine": "杂志编辑风",
    "vertical_oriental": "新中式竖排诗意",
    "mega_number": "巨型数字冲击",
    "split_asymmetric": "瑞士非对称分屏",
    "diagonal_kinetic": "斜切动感赛事",
    "ceremonial_center": "居中仪式感画框",
}


def generate_three_variants(
    brief: dict,
    out_dir: Path,
    archetypes: list[str] | None = None,
    scale: int = 2,
) -> dict:
    out_dir.mkdir(parents=True, exist_ok=True)
    sc_id = brief.get("scenario_id") or brief.get("scenario") or ""
    chosen = archetypes or SCENARIO_DEFAULT_TRIOS.get(sc_id, ["full_bleed_overlay", "editorial_magazine", "mega_number"])
    chosen = [a for a in chosen if a in ARCHETYPES][:3]

    variants = []
    for idx, arch in enumerate(chosen, 1):
        html_path = out_dir / f"variant_{idx}_{arch}.html"
        png_path = out_dir / f"variant_{idx}_{arch}.png"
        html_str = render_archetype_to_html(brief, archetype=arch)
        html_path.write_text(html_str, encoding="utf-8")
        rep = render_poster(html_path, png_path, scale=scale, auto_long=True)
        variants.append({
            "index": idx,
            "archetype": arch,
            "label": ARCH_LABELS.get(arch, arch),
            "html_path": str(html_path),
            "png_path": str(png_path),
            "pass": rep.get("pass", False),
            "errorCount": rep.get("errorCount", 0),
            "warnCount": rep.get("warnCount", 0),
            "issues": rep.get("issues", []),
        })

    # Stitch 3-up numbered picker card
    tw, th = 420, 746
    pad, gap, hdr = 28, 22, 82
    W = pad * 2 + tw * len(variants) + gap * max(0, len(variants) - 1)
    H = hdr + th + pad + 42
    canvas = Image.new("RGB", (W, H), (244, 246, 249))
    draw = ImageDraw.Draw(canvas)
    try:
        fh = ImageFont.truetype(r"C:\Windows\Fonts\msyhbd.ttc", 28)
        fl = ImageFont.truetype(r"C:\Windows\Fonts\msyhbd.ttc", 20)
    except Exception:
        fh = fl = ImageFont.load_default()

    draw.text((pad, 24), "3 套构图方案速览（回复 1 / 2 / 3 选用，或由视觉模型自动择优）", fill=(17, 19, 21), font=fh)
    for i, v in enumerate(variants):
        x = pad + i * (tw + gap)
        img = Image.open(v["png_path"]).convert("RGB").resize((tw, th), Image.Resampling.LANCZOS)
        canvas.paste(img, (x, hdr))
        badge_txt = f"方案 {v['index']} · {v['label']}"
        draw.text((x + 4, hdr + th + 10), badge_txt, fill=(214, 31, 44) if i == 0 else (30, 41, 59), font=fl)

    picker_path = out_dir / "variants_picker.png"
    canvas.save(picker_path, optimize=True)

    summary = {
        "picker_path": str(picker_path),
        "all_pass": all(v["pass"] and v["warnCount"] == 0 for v in variants),
        "variants": variants,
    }
    (out_dir / "variants_report.json").write_text(json.dumps(summary, ensure_ascii=False, indent=2), encoding="utf-8")
    return summary


def main():
    parser = argparse.ArgumentParser(description="Generate 3 distinct poster layout variants + picker card")
    parser.add_argument("brief_json", type=Path)
    parser.add_argument("output_dir", type=Path)
    parser.add_argument("--archetypes", type=str, default="", help="Comma-separated 3 archetypes")
    parser.add_argument("--scale", type=int, default=2)
    args = parser.parse_args()

    brief = json.loads(args.brief_json.read_text(encoding="utf-8"))
    archs = [a.strip() for a in args.archetypes.split(",") if a.strip()] or None
    summary = generate_three_variants(brief, args.output_dir, archetypes=archs, scale=args.scale)
    print(json.dumps(summary, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
