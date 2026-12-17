#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Multi-Variant Automatic Poster Generator & Side-by-Side Picker (3-Up Default / 6-Up Full Mode).
Given a single poster brief JSON:
  - Render preferred layouts, then replace failed options where possible.
  - Save the actual brief for each qualified option. Only qualified options
    appear in variants_picker.png. Rejected attempts remain in the report.
"""
import argparse
import html as html_lib
import json
import re
import sys
import time
from pathlib import Path
from PIL import Image, ImageDraw, ImageFont

sys.path.insert(0, str(Path(__file__).resolve().parent))
from font_loader import get_local_font_css
from layout_archetypes import ARCHETYPES, agenda_items, has_mega_stat, render_archetype_to_html
from render_and_inspect import render_poster, browser_batch

CURATED_DIR = Path(__file__).resolve().parents[1] / "assets" / "curated_heroes"
FONTS_DIR = Path(__file__).resolve().parents[1] / "assets" / "fonts"

CJK_FONT_CANDIDATES_BOLD = [
    r"C:\Windows\Fonts\msyhbd.ttc",
    r"C:\Windows\Fonts\simhei.ttf",
    "/System/Library/Fonts/PingFang.ttc",
    "/System/Library/Fonts/STHeiti Medium.ttc",
    "/usr/share/fonts/opentype/noto/NotoSansCJK-Bold.ttc",
    "/usr/share/fonts/noto-cjk/NotoSansCJK-Bold.ttc",
    "/usr/share/fonts/truetype/noto/NotoSansCJK-Bold.ttc",
    "/usr/share/fonts/truetype/wqy/wqy-zenhei.ttc",
    "/usr/share/fonts/truetype/wqy/wqy-microhei.ttc",
    "/usr/share/fonts/truetype/droid/DroidSansFallbackFull.ttf",
]

CJK_FONT_CANDIDATES_REGULAR = [
    r"C:\Windows\Fonts\msyh.ttc",
    r"C:\Windows\Fonts\msyhbd.ttc",
    r"C:\Windows\Fonts\simhei.ttf",
    "/System/Library/Fonts/PingFang.ttc",
    "/usr/share/fonts/opentype/noto/NotoSansCJK-Regular.ttc",
    "/usr/share/fonts/noto-cjk/NotoSansCJK-Regular.ttc",
    "/usr/share/fonts/truetype/noto/NotoSansCJK-Regular.ttc",
    "/usr/share/fonts/truetype/wqy/wqy-zenhei.ttc",
    "/usr/share/fonts/truetype/wqy/wqy-microhei.ttc",
    "/usr/share/fonts/truetype/droid/DroidSansFallbackFull.ttf",
]


def _load_cjk_pil_font(size: int, bold: bool = False):
    candidates = list(CJK_FONT_CANDIDATES_BOLD if bold else CJK_FONT_CANDIDATES_REGULAR)
    if FONTS_DIR.exists():
        for ext in ("*.ttf", "*.otf", "*.ttc"):
            for fp in sorted(FONTS_DIR.glob(ext)):
                if "barlow" not in fp.name.lower():
                    candidates.append(str(fp))
    for fp in candidates:
        if Path(fp).exists():
            try:
                return ImageFont.truetype(fp, size)
            except Exception:
                continue
    return None


def _render_picker_via_html(
    variants: list[dict],
    picker_path: Path,
    title_txt: str,
    sub_txt: str,
    cols: int,
    tw: int,
    th: int,
    pad: int,
    gap: int,
    hdr: int,
    lbl_h: int,
    W: int,
    H: int, browser=None,
) -> None:
    """Cross-platform HTML/Playwright fallback when no OS CJK TTF/TTC is available for Pillow."""
    cards = []
    for i, v in enumerate(variants):
        ht = f"（底图 {v['hero_tag']}）" if v["hero_tag"] else ""
        badge_txt = html_lib.escape(f"方案 {v['index']} · {v['label']}{ht}")
        uri = Path(v["png_path"]).resolve().as_uri()
        color = "#D61F2C" if i == 0 else "#1E293B"
        cards.append(
            f'<div style="width:{tw}px;display:flex;flex-direction:column;">'
            f'<img src="{uri}" style="width:{tw}px;height:{th}px;object-fit:cover;display:block;border-radius:4px;box-shadow:0 4px 12px rgba(15,23,42,0.08);">'
            f'<div style="height:{lbl_h}px;line-height:{lbl_h}px;font-size:19px;font-weight:800;color:{color};padding-left:4px;white-space:nowrap;overflow:hidden;text-overflow:ellipsis;">{badge_txt}</div>'
            f'</div>'
        )
    picker_html = f"""<!DOCTYPE html><html lang="zh-CN"><head><meta charset="UTF-8">
<style>{get_local_font_css()}
* {{ box-sizing:border-box; margin:0; padding:0; }}
body {{ width:{W}px; background:#F4F6F9; font-family:var(--font-sans); -webkit-font-smoothing:antialiased; }}
.poster-canvas {{ width:{W}px; height:{H}px; background:#F4F6F9; padding:{pad}px; display:flex; flex-direction:column; }}
</style></head><body><div class="poster-canvas">
  <div style="height:{hdr - pad}px;margin-bottom:6px;">
    <div style="font-size:26px;font-weight:900;color:#111315;line-height:1.25;">{html_lib.escape(title_txt)}</div>
    <div style="font-size:16px;font-weight:500;color:#525C6C;margin-top:6px;">{html_lib.escape(sub_txt)}</div>
  </div>
  <div style="display:grid;grid-template-columns:repeat({min(cols, len(variants))},{tw}px);gap:{gap}px;">
    {"".join(cards)}
  </div>
</div></body></html>"""
    html_path = picker_path.with_suffix(".html")
    html_path.write_text(picker_html, encoding="utf-8")
    rep = render_poster(html_path, picker_path, scale=1, auto_long=False, browser=browser)
    if not rep.get("pass"):
        raise ValueError("PICKER_FAILED")

SCENARIO_DEFAULT_TRIOS = {
    "01_external_recruitment": ["full_bleed_overlay", "editorial_magazine", "mega_number"],
    "02_internal_recruitment": ["editorial_magazine", "mega_number", "full_bleed_overlay"],
    "03_event_agenda": ["editorial_magazine", "full_bleed_overlay", "mega_number"],
    "04_invitation": ["vertical_oriental", "ceremonial_center", "full_bleed_overlay"],
    "05_training_promo": ["mega_number", "editorial_magazine", "diagonal_kinetic"],
    "06_product_launch": ["full_bleed_overlay", "mega_number", "editorial_magazine"],
    "07_security_compliance": ["mega_number", "editorial_magazine", "full_bleed_overlay"],
    "08_event_recruitment": ["diagonal_kinetic", "full_bleed_overlay", "mega_number"],
}

# Curated bright/diverse hero order per scenario (preferred bright heroes first)
SCENARIO_DIVERSE_HEROES = {
    "01_external_recruitment": [11, 6, 13, 5, 8, 15],
    "02_internal_recruitment": [11, 4, 12, 6, 14, 9],
    "03_event_agenda": [11, 6, 12, 1, 13, 9],
    "04_invitation": [11, 7, 12, 2, 13, 15],
    "05_training_promo": [11, 6, 12, 1, 13, 8],
    "06_product_launch": [11, 7, 13, 3, 14, 9],
    "07_security_compliance": [11, 6, 13, 3, 12, 9],
    "08_event_recruitment": [11, 8, 12, 1, 13, 3],
}

ARCH_LABELS = {
    "full_bleed_overlay": "整版出血大片压字",
    "editorial_magazine": "杂志编辑风",
    "vertical_oriental": "新中式竖排诗意",
    "mega_number": "巨型数字冲击",
    "diagonal_kinetic": "斜切动感赛事",
    "ceremonial_center": "居中仪式感画框",
}


def _hero_num_from_path(hero_path: str) -> str:
    m = re.search(r"hero_(\d+)\.jpg", str(hero_path or ""))
    return f"#{m.group(1)}" if m else ""


def _pick_diverse_heroes(brief: dict, count: int) -> list[str]:
    base_hp = str(brief.get("hero_path") or "")
    sc_id = brief.get("scenario_id") or brief.get("scenario") or ""
    if not sc_id:
        m = re.search(r"(0[1-8]_[a-z_]+)[/\\]hero_\d+\.jpg", base_hp)
        if m:
            sc_id = m.group(1)
    sc_dir = CURATED_DIR / sc_id if sc_id else None
    if not sc_dir or not sc_dir.exists():
        return [base_hp] * count

    # Start with user's chosen hero if valid, then fill distinct curated heroes
    picked = []
    if base_hp and Path(base_hp).exists():
        picked.append(str(Path(base_hp).resolve()))
    order = SCENARIO_DIVERSE_HEROES.get(sc_id, [6, 7, 8, 1, 2, 3])
    for num in order:
        cand = (sc_dir / f"hero_{num:02d}.jpg").resolve()
        if cand.exists() and str(cand) not in picked:
            picked.append(str(cand))
        if len(picked) >= count:
            break
    while len(picked) < count:
        picked.append(picked[-1] if picked else base_hp)
    return picked[:count]


def generate_three_variants(
    brief: dict,
    out_dir: Path,
    archetypes: list[str] | None = None,
    count: int = 3,
    diverse_heroes: bool = True,
    hero_rows: int = 0,
    scale: int = 1,
) -> dict:
    if brief.get("blocks") and not brief.get("items") and not brief.get("list_items"):
        raise ValueError(
            "multi_variant.py only supports archetype briefs (top-level 'items' <= 4). "
            "Detected compose-style 'blocks'; use patch_poster.py init directly with engine='compose'."
        )
    out_dir.mkdir(parents=True, exist_ok=True)
    started = time.perf_counter()
    agenda = agenda_items(brief)
    sc_id = brief.get("scenario_id") or brief.get("scenario") or ""
    default = ["full_bleed_overlay", "editorial_magazine", "mega_number"]
    preferred = SCENARIO_DEFAULT_TRIOS.get(sc_id, default)
    choices = archetypes or [*preferred, *ARCHETYPES]
    order = list(dict.fromkeys(a for a in choices if a in ARCHETYPES))
    if "mega_number" in order and not has_mega_stat(brief):
        order.remove("mega_number")

    rows = min(3, hero_rows) if hero_rows >= 2 else 1
    per_row = 3 if rows > 1 else max(1, min(6, count))
    requested = rows * per_row
    base = brief.get("hero_path") or ""
    heroes = _pick_diverse_heroes(brief, requested) if diverse_heroes else [base]
    variants, rejected = [], []
    first_candidate_ms = first_valid_ms = None
    seen = set()

    def elapsed():
        return round((time.perf_counter() - started) * 1000)

    def attempt(arch, hp):
        nonlocal first_candidate_ms, first_valid_ms
        if (arch, hp) in seen:
            return False
        seen.add((arch, hp))
        attempt_id = len(seen)
        v_brief = dict(brief, engine="archetype", archetype=arch, hero_path=hp)
        stem = out_dir / f"variant_{attempt_id}_{arch}"
        html_path, png_path = stem.with_suffix(".html"), stem.with_suffix(".png")
        html_path.write_text(render_archetype_to_html(v_brief), encoding="utf-8")
        rep = render_poster(html_path, png_path, scale=scale, auto_long=False, agenda=agenda, browser=engine, aspect="9:16")
        if first_candidate_ms is None:
            first_candidate_ms = elapsed()
        check = rep.get("agenda", {})
        candidate = {
            "attempt": attempt_id, "candidate_id": stem.name, "stage_ms": rep.get("stageMs"),
            "archetype": arch,
            "label": ARCH_LABELS.get(arch, arch),
            "hero_path": hp,
            "hero_tag": _hero_num_from_path(hp),
            "html_path": str(html_path),
            "png_path": str(png_path),
            "pass": bool(rep.get("pass") and check.get("pass") and png_path.is_file()),
            "agenda": check,
            "elapsed_ms": rep.get("elapsedMs"),
            "errorCount": rep.get("errorCount", 0),
            "warnCount": rep.get("warnCount", 0),
            "issues": rep.get("issues", []), "designWarnings": rep.get("designWarnings",[]),
        }
        if not candidate["pass"]:
            candidate["reason"] = rep.get("reason") or next(
                (i["type"] for i in candidate["issues"] if i["severity"] == "ERROR"), "RENDER_FAILED")
            rejected.append(candidate)
            return False
        if first_valid_ms is None:
            first_valid_ms = elapsed()
        brief_path = stem.with_suffix(".json")
        brief_path.write_text(json.dumps(v_brief, ensure_ascii=False, indent=2), encoding="utf-8")
        candidate.update(index=len(variants) + 1, brief_path=str(brief_path))
        variants.append(candidate)
        return True

    with browser_batch() as engine:
        # Keep the preferred matrix intact when possible. Never repeat a layout/hero pair.
        for row in range(rows):
            filled = 0
            for arch in order:
                hp = heroes[(row if rows > 1 else filled) % len(heroes)]
                if attempt(arch, hp):
                    filled += 1
                if filled == per_row:
                    break
        if variants and len(variants) < requested and diverse_heroes and not archetypes:
            # If a layout was ineligible, reuse a proven layout with a different hero.
            used = {v["hero_path"] for v in variants}
            backups = sorted(heroes, key=lambda h: h in used)
            for arch in dict.fromkeys(v["archetype"] for v in variants):
                hp = next((h for h in backups if (arch, h) not in seen), None)
                if hp is not None:
                    attempt(arch, hp)
                if len(variants) == requested:
                    break

        picker_path = _make_picker(variants, out_dir, engine) if variants else None
    complete = len(variants) == requested
    summary = {
        "picker_path": str(picker_path) if picker_path else None,
        "requested_count": requested,
        "selectable_count": len(variants),
        "count_met": complete,
        "all_pass": complete and all(v["pass"] for v in variants),
        "content_pass": bool(variants) and all(v["agenda"]["pass"] for v in variants),
        "preview_batches": 1, "route": "archetype", "cohort": "selection",
        "preview_count": len(seen), "scale": scale, "browser_launches": 1,
        "render_count": len(seen),
        "first_candidate_ms": first_candidate_ms,
        "first_valid_ms": first_valid_ms,
        "elapsed_ms": elapsed(),
        "variants": variants,
        "rejected": rejected,
    }
    if not complete:
        summary["fallback"] = variants[0]["brief_path"] if variants else "USE_CANVAS"
    (out_dir / "variants_report.json").write_text(json.dumps(summary, ensure_ascii=False, indent=2), encoding="utf-8")
    return summary


def _make_picker(variants: list[dict], out_dir: Path, browser=None) -> Path:
    # Stitch 1x3 or 2x3 numbered picker card
    cols = 3
    rows = (len(variants) + cols - 1) // cols
    tw, th = (380, 675) if rows > 1 else (420, 746)
    pad, gap, hdr, lbl_h = 28, 22, 86, 44
    W = pad * 2 + tw * min(cols, len(variants)) + gap * max(0, min(cols, len(variants)) - 1)
    H = hdr + rows * (th + lbl_h) + gap * max(0, rows - 1) + pad
    title_txt = f"{len(variants)} 套构图方案速览（回复 1~{len(variants)} 选用，或指定『方案 X + 底图 #Y』自由混搭）"
    sub_txt = "想看更多背景？回复『看底图』查看本场景全部 15 款离线底图" + ("；回复『看全部6版式』展开全量构图" if len(variants) == 3 else "")
    if len(variants) < 3:
        title_txt = f"{len(variants)} 套可选方案"
        sub_txt = "按下方编号选用，或改用自由画布。"
    picker_path = out_dir / "variants_picker.png"

    fh = _load_cjk_pil_font(26, bold=True)
    fs = _load_cjk_pil_font(16, bold=False)
    fl = _load_cjk_pil_font(19, bold=True)

    if fh and fs and fl:
        canvas = Image.new("RGB", (W, H), (244, 246, 249))
        draw = ImageDraw.Draw(canvas)
        draw.text((pad, 18), title_txt, fill=(17, 19, 21), font=fh)
        draw.text((pad, 54), sub_txt, fill=(82, 92, 108), font=fs)

        for i, v in enumerate(variants):
            r, c = divmod(i, cols)
            x = pad + c * (tw + gap)
            y = hdr + r * (th + lbl_h + gap)
            src_img = v["png_path"]
            img = Image.open(src_img).convert("RGB").resize((tw, th), Image.Resampling.LANCZOS)
            canvas.paste(img, (x, y))
            ht = f"（底图 {v['hero_tag']}）" if v["hero_tag"] else ""
            badge_txt = f"方案 {v['index']} · {v['label']}{ht}"
            draw.text((x + 4, y + th + 10), badge_txt, fill=(214, 31, 44) if i == 0 else (30, 41, 59), font=fl)

        canvas.save(picker_path, optimize=True)
    else:
        _render_picker_via_html(variants, picker_path, title_txt, sub_txt, cols, tw, th, pad, gap, hdr, lbl_h, W, H, browser)

    return picker_path


def main():
    parser = argparse.ArgumentParser(description="Generate 3 or 6 distinct poster layout variants + picker card")
    parser.add_argument("brief_json", type=Path)
    parser.add_argument("output_dir", type=Path)
    parser.add_argument("--archetypes", type=str, default="", help="Comma-separated archetype names")
    parser.add_argument("--count", type=int, default=3, help="Number of variants (3 default, or 6 for full grid)")
    parser.add_argument("--hero-rows", type=int, default=0, help="Matrix mode: 2 or 3 heroes x 3 archetypes each (e.g. --hero-rows 2 => 2x3 grid)")
    parser.add_argument("--same-hero", action="store_true", help="Use the same hero image for all variants instead of diverse pairing")
    parser.add_argument("--scale", type=int, default=1)
    args = parser.parse_args()

    brief = json.loads(args.brief_json.read_text(encoding="utf-8"))
    archs = [a.strip() for a in args.archetypes.split(",") if a.strip()] or None
    summary = generate_three_variants(
        brief,
        args.output_dir,
        archetypes=archs,
        count=args.count,
        diverse_heroes=not args.same_hero,
        hero_rows=args.hero_rows,
        scale=args.scale,
    )
    print(json.dumps(summary, ensure_ascii=False, indent=2))
    if not summary["variants"]:
        sys.exit(2)


if __name__ == "__main__":
    main()
