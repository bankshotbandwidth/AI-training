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
from decimal import Decimal
import json
import re
import shutil
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from brand_vi import get_brand_logo_data_uri, get_brand_palette, list_available_brands
from color_extractor import (
    detect_safe_text_zone,
    sample_art, resolve_palette,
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
    chart_metadata,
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
    try:
        raw = args.data.strip()
        if not raw.startswith(("[", "{")):
            raw = Path(raw).read_text(encoding="utf-8-sig")
        items = json.loads(raw, parse_float=Decimal)
        if isinstance(items, dict) and "items" in items:
            items = items["items"]
        svg = render_chart_svg(
            args.type, items, title=args.title, center_value=args.center_value,
            unit=args.unit, mode=args.mode, mood=args.mood, accent=args.accent,
            dark=True if args.dark else (False if args.light else None),
            width=args.width, uid_prefix=args.uid,
        )
    except (ValueError, OSError) as exc:
        message = "Cannot read chart data file" if isinstance(exc, OSError) else str(exc)
        print(json.dumps({"error": "INVALID_CHART_DATA", "detail": message}, ensure_ascii=False),
              file=sys.stderr)
        sys.exit(2)
    if args.output:
        dst = Path(args.output).resolve()
        dst.parent.mkdir(parents=True, exist_ok=True)
        dst.write_text(svg, encoding="utf-8")
        info = chart_metadata(svg)
        print(json.dumps({
            **info,
            "output": str(dst),
            "type": info["actual_type"],
            "items": info["rendered_count"],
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


_ALIASES = {
    "篮球赛":"篮球", "篮球比赛":"篮球", "图书室":"图书馆", "阅读室":"图书馆",
    "阅览室":"图书馆", "书籍":"书本", "演讲厅":"报告厅", "阶梯教室":"教室",
    "单车":"骑行", "自行车":"骑行", "草坪":"草地", "安全盾牌":"盾牌",
    "办公楼":"建筑", "礼堂":"报告厅", "骑自行车":"骑行", "骑车":"骑行", "自行车赛":"骑行",
    "手冲咖啡":"咖啡","麦克风话筒":"麦克风","话筒":"麦克风","书房":"书架","观众席":"报告厅", "露营":"帐篷", "山峰":"远山", "大礼堂":"报告厅",
}
_RELATED = {"书本":"书页", "图书馆":"书架", "篮球":"球类", "办公空间":"协作空间",
            "园区建筑":"玻璃幕墙", "纸张":"折纸", "教室":"报告厅"}


def visual_terms(text, vocabulary=()):
    """Only a short visual brief belongs here. Strip exclusions before looking for nouns."""
    blocked = []
    def exclude(m):
        for word in re.split("[、和或]", m[1]):
            word = word.removeprefix("使用").removesuffix("插画").removesuffix("图").removesuffix("照片")
            if word:
                blocked.append(_ALIASES.get(word,word))
        return ""
    text = re.sub(r"(?:不要|不用|禁止|排除|别用|不含)([^,，。；;\s]+)",exclude,text or "")
    text = re.sub(r"[^,，。；;\s]*(?:集合|签到|举办|举行|地点)[^,，。；;\s]*","",text)
    specific = bool(re.search(r"(?:[一-龥]{2,}园区|本公司|我司|本校|总部).*(?:实景|实拍|真实)|真实的?[一-龥]{2,}园区",text))
    medium = "photo" if re.search("实拍|摄影|照片|真实|实景",text) else "illustration" if "插画" in text else None
    word = re.sub("仅用|只用|使用|主画面|背景|主视觉|实拍|真实|实景|照片|摄影|插画|[，,。；; ]","",text)
    # Qualifiers often arrive inside a single subject field, e.g. library interior.
    # Keep the longest concrete noun. A named location must never become a generic match.
    if not specific and not re.search(r"(?:本校|本公司|我司|总部|[一-龥]{2,}园区)",word):
        nouns = set(_ALIASES) | set(_ALIASES.values()) | {
            "篮球场","图书馆","书架","骑行","报告厅","纸飞机","阶梯教室","园区建筑","折纸","玻璃幕墙",
            "书桌","野餐","旋转楼梯","会议厅","开放式办公空间","灯泡","会展中心","水墨","山水"}
        nouns.update(vocabulary)
        word = next((n for n in sorted(nouns,key=lambda n:(-len(n),n)) if n in word),word)
    word = _ALIASES.get(word,word)
    return ("" if specific or len(word)<2 else word), blocked, medium


def frame_plan(recipe, aspect, lines=0, uploads=0):
    from canvas_facts import ASPECT_PRESETS
    w,h = ASPECT_PRESETS[aspect]
    if w >= h:
        return [("full",w,h),("split",round(.58*w),h)]
    # Reserve type, image captions and the action area before assigning the art.
    reserve = 250 + max(3,lines)*60 + (234 if uploads>=3 else 0)
    space = h-reserve
    if space < .18*h:
        return [("split",round(.38*w),h-144)]
    tall = min(space,round(h*(.54 if recipe in ("07","01") else .44)))
    short = min(space,round(.32*h))
    alt = ("split",round(.44*w),h-144) if lines<=5 else ("header",w,short)
    return list(dict.fromkeys([("header",w,tall),alt]))


def fit_frame(meta, slot, tone_ok, zone=None):
    name,w,h = slot
    a,b = meta["source"]
    ratio = w*b/(h*a)
    keep = min(ratio,1/ratio)
    box = meta.get("focus_box") if meta.get("reviewed") else None
    parts = [(20,keep),(15,int(tone_ok))]
    pos = [.5,.5]
    if box:
        fraction = 1
        for axis,span in enumerate((min(1,ratio),min(1,1/ratio))):
            lo,hi = box[axis],box[axis+2]
            start = max(0,min(1-span,(lo+hi-span)/2))
            if span<1:
                pos[axis] = round(start/(1-span),3)
            fraction *= max(0,min(hi,start+span)-max(lo,start))/(hi-lo)
        parts.append((40,fraction))
    if zone:
        parts.append((25,int(zone in meta.get("quiet",[meta.get("safe")]))))
    quality = sum(w*v for w,v in parts)/sum(w for w,_ in parts)
    if meta.get("frames") and name not in meta["frames"]:
        quality -= .05
    return quality,dict(frame=name,size=[w,h],slot_keep_pct=round(100*keep),position=pos)


def hero_candidates(scenario, aspect, zone=None, tone=None, chosen=None, subject=None, *, frames=None, exclude=()):
    from canvas_facts import ASPECT_PRESETS
    rows = json.loads((CURATED_DIR/"manifest.json").read_text(encoding="utf-8"))["heroes"]
    vocabulary = {n for row in rows for n in row.get("composition",{}).get("subjects",[]) if len(n)>=2}
    word, blocked, medium = visual_terms(subject,vocabulary)
    blocked.extend(_ALIASES.get(b,b) for b in exclude if b)
    ranked = []
    for row in rows:
        meta = row.get("composition") or {}
        tag = row["style_tag"]
        labels = [tag,*meta.get("subjects",[])]
        kind = meta.get("medium") or ("photo" if "摄影" in tag else "illustration" if "插画" in tag else "")
        if chosen:
            if row["id"]!=chosen:
                continue
        elif (medium and kind!=medium) or any(b in t for b in blocked for t in labels):
            continue
        # A small background detail should not outrank the requested subject.
        exact = word in meta.get("subjects",[])
        direct = bool(word and (exact or word in tag) and (not medium or kind==medium))
        related = not direct and word in _RELATED and _RELATED[word] in tag
        if not (chosen or direct or related or row["scenario"]==scenario):
            continue
        x,y,loss = meta.get("crops",{}).get(aspect,[.5,.5,None])
        hint = meta.get("safe")
        tone_ok = not tone or row["tone"]==tone
        score = (loss if loss is not None else .5) + .2*bool(zone and hint!=zone) + .1*(not tone_ok)
        if meta.get("confidence")=="low":
            score += .05
        w,h = ASPECT_PRESETS[aspect]
        a,b = meta.get("source",(w,h))
        keep = min(w*b/(h*a),h*a/(w*b))
        extra = {}
        if frames and meta.get("source"):
            quality,extra = max((fit_frame(meta,f,tone_ok,zone) for f in frames[:2]),key=lambda v:v[0])
            score = .15*score + .85*(1-quality)
            hint = meta.get("quiet",[hint])[0]
        rank = 0 if direct else 1 if related else 2
        item = dict(id=row["id"],file=row["file"],style=tag,tone=row["tone"],zone=hint,
                    focus=meta.get("focus_box",meta.get("focus")),loss=loss,confidence=meta.get("confidence","unknown"),
                    match=("direct","related","fallback")[rank],role="hero" if direct else "background",
                    medium=kind or None, family=meta.get("family",row["id"]))
        item.update(position=[x,y])
        item.update(extra)
        ranked.append(((rank,score - (.12 if direct and exact else 0),-keep,row["id"]),item))
    ranked.sort(key=lambda pair:pair[0])
    best = []
    while ranked and len(best)<3:
        key = ranked[0][0]
        seen = {r["family"] for r in best}
        idx = next((i for i,(k,r) in enumerate(ranked) if frames and k[0]==key[0] and k[1]<=key[1]+.08
                    and r["family"] not in seen),0)
        best.append(ranked.pop(idx)[1])
    for r in best:
        if not r["zone"]:
            r["zone"] = detect_safe_text_zone(CURATED_DIR/r["file"])["best_zone"]
    return best


def composition_options(tones, heroes, aspect, recipe=None):
    """Offer image-specific alternatives. The author still owns all markup and typography."""
    from canvas_facts import ASPECT_PRESETS
    width, height = ASPECT_PRESETS[aspect]
    indexed = {h["path"]:h for h in heroes}
    options = []
    for tone in tones:
        hero = indexed.get(tone["path"], {})
        focus = hero.get("focus")
        if focus and (hero.get("frame") or hero.get("confidence") != "low"):
            x, y = (focus[0]+focus[2])/2, (focus[1]+focus[3])/2
        else:
            x, y = tone["detail_xy"]
        # An image can lose most of its content when covering the entire canvas.
        relative = max(tone["ratio"],.001) * height / width
        keep = min(relative, 1/relative)
        side = tone["quiet"]
        # If the indicated strip contains the focal point, don't put type over it.
        covered = {"left":x<.36,"right":x>.64,"top":y<.36,"bottom":y>.64}[side]
        if hero.get("frame"):
            # Check the quiet strip after cropping. A strip from the full image
            # can disappear in its recommended frame or overlap the subject.
            fw,fh = hero["size"]
            ratio = fw / (fh*tone["ratio"])
            sx,sy = min(1,ratio),min(1,1/ratio)
            px,py = hero["position"]
            l,t,r,b = focus or [x,y,x,y]
            margins = {"left":(l-px*(1-sx))/sx, "right":1-(r-px*(1-sx))/sx,
                       "top":(t-py*(1-sy))/sy, "bottom":1-(b-py*(1-sy))/sy}
            side = hero["zone"]
            room = margins.get(side,0)
            names = dict(left="左",right="右",top="上",bottom="下")
            cue = {"split":"图文对开", "header":"横向出血", "full":"全幅主图"}[hero["frame"]]
            if room>=.28 and not tone["busy"]:
                cue += f"，{names[side]}侧约{int(room*100)}%可试题字"
            else:
                cue += "，题字贴图外沿，不压主体"
            if hero["slot_keep_pct"] < 60:
                cue += "，优先按原图比例缩短图框或contain"
            cue += {"02":"，姓名沿肩线", "05":"，时间列贯穿议程", "07":"，等权岗位紧接投递",
                    "08":"，关键日期并置", "01":"，短题可低置"}.get(recipe,"")
        elif not hero:
            if tone["ratio"] < .88:
                cue = "竖幅用人物视线带出标题，试全高侧栏或让肩线与文字基线相接，不切头顶"
            elif tone["ratio"] > 1.18:
                cue = "横幅沿长边展开为主视觉，取图中线条连接下方时间或数据，实物露全"
            else:
                cue = "方图沿网格错落排，一大一小建立主次，图签贴图，人物信息不重复"
        elif keep < .53:
            cue = ("保留横向全景，让建筑或地平线延伸成信息分界，标题可跨图边"
                   if relative>1 else "竖幅图占一侧，另一侧排大标题，沿照片边线对齐时间")
        elif covered or tone["busy"]:
            cue = ("主体靠右，标题靠左" if x>.5 else "主体靠左，标题靠右") + "，字区局部实底过渡，勿全图蒙白"
        elif side in ("left","right"):
            cue = ("沿左侧" if side=="left" else "沿右侧") + "留白窄排，图像出血，时间沿标题轴排"
        else:
            cue = ("上方题字，主体向下延伸" if side=="top" else "上方保留主体，标题低置，底线收住日期")
        options.append(dict(id=tone["id"], cover_pct=round(100*keep), idea=cue))
    return options


def cmd_prepare(args):
    """Assemble one phase, retaining successful artifacts across a partial retry."""
    import hashlib
    folder = Path(args.session).resolve()
    folder.mkdir(parents=True,exist_ok=True)
    started = time.perf_counter()
    recipes = json.loads((RECIPES_DIR/"index.json").read_text(encoding="utf-8"))
    result = {"phase":args.phase, "steps":{}}
    cache_file=folder/".prepare.json"
    try:
        cache=json.loads(cache_file.read_text(encoding="utf-8"))
    except (OSError,ValueError):
        cache={}
    def step(name, producer, source=None):
        begin = time.perf_counter()
        rec = result["steps"][name] = {}
        try:
            dest = folder/name
            if dest.is_symlink():
                raise ValueError("INVALID_OUTPUT")
            if isinstance(source,Path):
                stamp=source.stat()
                source=(source.name,stamp.st_size,stamp.st_mtime_ns,hashlib.sha256(source.read_bytes()).digest())
            signature=hashlib.sha256(repr((name,source)).encode()).hexdigest()
            previous=cache.get(name,{})
            if (source is not None and previous.get("key")==signature and dest.is_file()
                and hashlib.sha256(dest.read_bytes()).hexdigest()==previous.get("digest")):
                rec.update(status="cached",digest=previous["digest"][:16])
                return True
            data = producer()
            if isinstance(data,str):
                data = data.encode("utf-8")
            if dest.is_file() and dest.read_bytes()==data:
                rec["status"]="cached"
            else:
                dest.write_bytes(data)
                rec["status"]="ok"
            digest=hashlib.sha256(data).hexdigest()
            cache[name]=dict(key=signature,digest=digest)
            rec["digest"]=digest[:16]
            return True
        except (ValueError, OSError, KeyError, TypeError) as exc:
            rec.update(status="error",code=type(exc).__name__)
            return False
        finally:
            rec["ms"]=round((time.perf_counter()-begin)*1000)

    if args.phase=="picker":
        for name in ("recipes_sheet.jpg","palettes_sheet.jpg"):
            step(name,lambda:(PICKERS_DIR/name).read_bytes(),PICKERS_DIR/name)
        result.update(recipes=[[i["id"][:2],i["title"],i["aspect"]] for i in recipes],
                      palettes=[[p["id"][:2],p["name"].split(" · ")[0]] for p in list_mood_palettes()],
                      color_guide="按指定色优先。无指定时，让主图与点色相互呼应或互补，"
                                  "人文可用纸色或绛红，建筑可用银蓝，运动可试撞色。"
                                  "没有色彩要求时选浅底与墨字，--detail 只点一处。")
    else:
        recipe = next((r for r in recipes if args.recipe in (r["id"],r["id"][:2])),None)
        mood = get_mood_palette(args.mood) if args.mood else None
        if args.recipe:
            if recipe:
                result["recipe_info"] = {k:recipe[k] for k in ("title","aspect","use_for")}
            step("recipe.html",lambda:(RECIPES_DIR/recipe["file"]).read_bytes(),RECIPES_DIR/recipe["file"] if recipe else None)
        if mood:
            result["colors"] = {k: mood[k] for k in ("bg", "ink", "accent")}
            result["type_hint"] = ("只用一组标题字与 --font-sans。文艺/人文试 --font-art-serif，行动感用 --font-display，理性用粗黑。"
                                       "标题约正文的 2.6–3.5 倍，短标题可更大。两级字重、一条对齐轴、用间距分组。"
                                       "墨字为主，--detail 只强调一处。"
                                       "短稿不堆叠卡片，少量条目用分隔线。机构和标题各一次。无来源英文、链接尾码和标语省略。"
                                       "六字内标题一行，长标题按词断行，禁单字收尾。亮色只作细线，勿铺满标签、页脚或标题。")
        step("fonts.css",get_local_font_css)
        if args.qr:
            step("qr.svg",lambda:generate_qr_svg(args.qr),args.qr)
        aspect = args.aspect or (recipe or {}).get("aspect","9:16")
        code = (args.recipe or "")[:2]
        frames = frame_plan(code,aspect,args.lines,len(args.sample)) if code and not args.no_frame else None
        result.update(aspect=aspect,mood=(mood or {}).get("id"),heroes=[])
        if args.hero and not any(args.hero.startswith(f"sc0{i}_") and args.hero[5:].isdigit() for i in range(1,9)):
            user = (folder/args.hero).resolve()
            if user.is_relative_to(folder) and user.is_file():
                result["heroes"].append(dict(path=args.hero,zone=detect_safe_text_zone(user)["best_zone"],user=True))
            else:
                result["error"]="MISSING_USER_ASSET"
        elif args.scenario or args.hero:
            tone = ("dark" if mood["dark"] else "light") if mood else None
            for row in hero_candidates(args.scenario,aspect,args.zone,tone,args.hero,args.subject,frames=frames,exclude=args.exclude):
                src = CURATED_DIR/row.pop("file")
                row["path"] = row["id"]+src.suffix
                if step(row["path"],src.read_bytes,src):
                    result["heroes"].append(row)
            if args.subject:
                result["subject_matches"] = [r["path"] for r in result["heroes"] if r["match"]=="direct"]
                if not result["subject_matches"]:
                    result["fallback"]="无精确主体，备选只作背景。指定地点实拍需用户提供。"
            if not result["heroes"] and (args.hero or not (args.subject or args.exclude)):
                result["error"]="NO_MATCHING_HERO"
        if mood:
            mode = args.color_mode or ("hybrid" if code or args.scenario else "photo")
            result["color_mode"] = mode
            css = mood["css_vars"]
            if mode=="locked" and not args.custom_color:
                css = css.replace(":root {",":root { --palette-lock:1;")
            result["tones"] = []
            sources = [h["path"] for h in result["heroes"]] + args.sample
            for index, name in enumerate(dict.fromkeys(sources), 1):
                try:
                    source = (folder/name).resolve()
                    if Path(name).is_absolute() or not source.is_relative_to(folder) or not source.is_file():
                        raise ValueError("invalid source")
                    art = sample_art(source, mood["dark"])
                except (ValueError, OSError, RuntimeError):
                    result.setdefault("unsampled", []).append(index)
                    continue
                key = f"t{index}"
                pal = resolve_palette(mood,art.pop("palette"),mode)
                result["tones"].append(dict(id=key, path=name, role="user" if name in args.sample else "hero", **art, accent=pal["accent"],
                                            ink=pal["ink"], bg=pal["bg"]))
                selector = f'.poster-canvas[data-tone="{key}"]'
                css += "\n"+format_palette_css_vars(pal).replace(":root",selector)
            if result["tones"]:
                result["directions"] = composition_options(result["tones"],result["heroes"],aspect,code)
                result["balance"] = "先扣边距、文字和原码，余量放大主图和组距，末栏紧随正文。实物按原比例同排，图签贴图。"
                result["art_hint"] = "size为建议图框，position为0–1。根写入画图的data-tone，用变量。标题放净区，保留主体原色。"
            elif mode!="locked":
                result["fallback_color"]="无可用图，保留色板"
            # Defaults have zero specificity. Ordinary authored rules win.
            # Do not hide overflow, truncate text or force a layout model.
            from canvas_facts import ASPECT_PRESETS
            w,h=ASPECT_PRESETS[aspect]
            css += (f"\n:where(.poster-canvas){{width:{w}px;height:{h}px;position:relative;"
                    "background:var(--bg);color:var(--ink);font-family:var(--font-sans);"
                    "font-size:34px;line-height:1.35;letter-spacing:.04em}"
                    ":where(.poster-canvas,.poster-canvas *){box-sizing:border-box}"
                    ":where(.poster-canvas h1){font-size:106px;line-height:1.1;letter-spacing:0;text-wrap:balance}"
                    ":where(.poster-canvas :is(h1,h2,h3,p,figure)){margin:0}"
                    ":where(.poster-canvas img){display:block;object-fit:contain}")
            if args.qr:
                css += "\n:where([data-qr]){width:192px;aspect-ratio:1;flex:none} :where([data-qr])>svg{display:block;width:100%;height:auto}"
            step("palette.css", lambda:css, css)
        elif args.mood:
            step("palette.css",lambda:mood["css_vars"])
    if any(v["status"]=="error" for v in result["steps"].values()):
        result["error"]="PREPARE_INCOMPLETE"
    if not cache_file.is_symlink():
        cache_file.write_text(json.dumps(cache),encoding="utf-8")
    result["elapsedMs"]=round((time.perf_counter()-started)*1000)
    print(json.dumps(result,ensure_ascii=False))


def main() -> None:
    parser = argparse.ArgumentParser(description="Atomic Offline Primitives for BYD Poster Maker v3")
    sub = parser.add_subparsers(dest="cmd", required=True)

    from canvas_facts import ASPECT_PRESETS
    prep = sub.add_parser("prepare", help="Stage picker walls, then assets after confirmation")
    prep.add_argument("phase", choices=("picker","assets"))
    prep.add_argument("--session",required=True)
    prep.add_argument("--recipe")
    prep.add_argument("--mood")
    prep.add_argument("--scenario")
    prep.add_argument("--sample", action="append", default=[], help="Sample a session photo, repeat for more")
    prep.add_argument("--hero",help="User image relative to session or curated ID")
    prep.add_argument("--aspect",choices=ASPECT_PRESETS)
    prep.add_argument("--custom-color",action="store_true",help="Explicit user color overrides")
    prep.add_argument("--color-mode",choices=("locked","photo","hybrid"))
    prep.add_argument("--lines",type=int,default=5,help="Estimated lines of required copy")
    prep.add_argument("--exclude",action="append",default=[],help="Excluded visual noun")
    prep.add_argument("--no-frame",action="store_true",help="Use canvas ratio only")
    prep.add_argument("--subject", help="Prefer this concrete subject in catalog style tags")
    prep.add_argument("--zone",choices=("left","right","top","bottom"))
    prep.add_argument("--qr",help="Only a user-provided URL")
    prep.set_defaults(func=cmd_prepare)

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
    p_ch.add_argument("--data", required=True, help="JSON array or file with [{id?, label, value, max?, sub?, color?}]")
    p_ch.add_argument("--title", default="", help="Optional chart / center title")
    p_ch.add_argument("--center-value", default="", help="Optional center callout value for donut chart")
    p_ch.add_argument("--mode", choices=("share", "count"), help="Donut: percentages or raw counts")
    p_ch.add_argument("--unit", default=None, help="Value suffix unit (default: %%, pass '' for plain numbers)")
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
