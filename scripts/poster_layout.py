"""Deterministic first draft. The CLI and the model host share the same planner."""
import argparse
from html import escape
import json
from pathlib import Path
import re
import sys
import unicodedata

sys.path.insert(0, str(Path(__file__).resolve().parent))
from canvas_facts import ASPECT_PRESETS, compact, read_facts, validate
from color_extractor import checked_raster, get_mood_palette, sample_art, resolve_palette, format_palette_css_vars
from font_loader import get_local_font_css
from make_qrcode import generate_qr_svg
from procedural_graphics import render_chart_svg, chart_metadata

RECIPES = Path(__file__).resolve().parents[1] / "references/recipes"
FIXED = {"05": "05_summit_timeline_9_16.html", "07": "07_recruitment_bento_9_16.html"}
TEXT = ("title", "tag", "person", "role", "qr_label")
FIELDS = (*TEXT, "items", "details", "hero", "compact")


class LayoutError(ValueError):
    """Actionable, non-sensitive feedback for a retry or a human decision."""


def clean(value):
    if not isinstance(value, str) or len(value)>500 or not value.strip() or "\x00" in value:
        raise LayoutError("INVALID_TEXT 用非空短文本填写，省略无内容的字段")
    return value.strip()


def validate_brief(brief):
    if not isinstance(brief, dict) or set(brief)-set(FIELDS) or "title" not in brief:
        raise LayoutError("INVALID_FIELDS 必填 title，仅接受业务字段")
    data = {k:clean(brief[k]) for k in (*TEXT, "hero") if k in brief}
    for key in ("items", "details"):
        arr = brief.get(key, [])
        if not isinstance(arr,list) or len(arr)>12:
            raise LayoutError("CAPACITY 逐条传入字符串数组，超过12条请分稿")
        data[key] = [clean(v) for v in arr]
    if type(brief.get("compact",False)) is not bool:
        raise LayoutError("INVALID_COMPACT")
    data["compact"] = brief.get("compact",False)
    if data.get("role") and not data.get("person"):
        raise LayoutError("NEED_PERSON 职务须与姓名同时给出")
    return data


def measure(text):
    return sum(1 if unicodedata.east_asian_width(c) in "WF" else .59 for c in text)


def title_size(text, width, maximum):
    # Conservative sizing; Chromium verifies actual lines after loading local fonts.
    for size in range(maximum,75,-2):
        if measure(text)*size <= width*1.94:
            return size
    if measure(text)*76 > width*2.92:
        raise LayoutError("TITLE_CAPACITY 原标题超出三行，请确认改画幅或精简")
    return 76


def image_info(folder, name):
    from PIL import ImageOps
    file = folder/name
    if (Path(name).is_absolute() or ".." in Path(name).parts or "\\" in name
            or re.search(r'[<>"\x00-\x1f?#%:]',name)):
        raise LayoutError("INVALID_ASSET 使用会话内相对图片名")
    try:
        with checked_raster(file,root=folder) as im:
            if im.width*im.height>40_000_000:
                raise LayoutError("IMAGE_TOO_LARGE")
            im.thumbnail((256,256))
            thumb = ImageOps.exif_transpose(im)
            alpha = thumb.convert("RGBA").getchannel("A").histogram()
            transparent = sum(alpha[:20])/sum(alpha)
            if transparent>.95:
                raise LayoutError("EMPTY_IMAGE 请替换透明空图")
            return thumb.width/thumb.height, .08<=transparent<=.78 and sum(alpha[225:])>.18*sum(alpha)
    except LayoutError:
        raise
    except (OSError, ValueError) as exc:
        raise LayoutError("INVALID_ASSET 请核对原附件或重新准备素材") from exc


def fill_fixed(recipe, values):
    """Use the shipped, audited source only. No user HTML, partial fields or fallback copy."""
    source = (RECIPES/FIXED[recipe]).read_text(encoding="utf-8")
    if set(re.findall(r"{{(\w+)}}",source)) != set(values):
        raise LayoutError("TEMPLATE_SLOTS_CHANGED")
    return re.sub(r"{{(\w+)}}",lambda m:values[m[1]],re.sub(r"<!--.*?-->","",source,flags=re.S))


def timeline(groups):
    rows = []
    for group in groups:
        keep = group["keep"]
        if len(keep)<2:
            raise LayoutError("INVALID_AGENDA 每组需有时间和内容")
        rows.append(f'<div class="tl-item" data-fact-group="{group["id"]}">'
                    f'<span class="tl-time">{escape(keep[0])}</span>'
                    f'<span class="tl-topic">{escape(" ".join(keep[1:]))}</span></div>')
    return "".join(rows)


def compose(folder, brief, facts, *, recipe, aspect, heroes=(), tones=(), charts=(), qr=False,
            lock=False):
    """Select a compatible structure. Every supplied field is placed or rejected."""
    validate(facts)
    data = validate_brief(brief)
    if recipe not in {f"{i:02}" for i in range(1,13)}:
        raise LayoutError("INVALID_RECIPE")
    if aspect not in ASPECT_PRESETS or facts.get("aspect",aspect)!=aspect:
        raise LayoutError("ASPECT_CONFLICT 按指定比例重新准备")
    width,height = ASPECT_PRESETS[aspect]
    wide = width>height
    groups, labels = facts.get("required_groups",[]), facts.get("asset_labels",{})
    required = facts.get("required_assets",[])
    if len(set(required))!=len(required) or len({v["id"] for v in labels.values()})!=len(labels):
        raise LayoutError("DUPLICATE_BINDING 附件及图签编号须唯一")
    pictures = [n for n in required if labels.get(n,{}).get("kind")!="qr"]
    codes = [n for n in required if n not in pictures]
    if len(codes)+int(qr)>1 or bool(facts.get("required_qr"))!=bool(qr):
        raise LayoutError("QR_CONFLICT 核对原码与原网址")
    if len(pictures)>6 or len(charts)>2 or len(groups)>10:
        raise LayoutError("CAPACITY 超过单稿容量，保留原文请求拆分")
    if data.get("qr_label") and not (codes or qr):
        raise LayoutError("NEED_QR 缺少对应二维码")
    if codes and data.get("qr_label") and compact(data["qr_label"])!=compact(labels[codes[0]]["label"]):
        raise LayoutError("QR_LABEL 仅使用原码用途")
    items,details = data["items"],data["details"]
    if len({compact(i) for i in items})!=len(items):
        raise LayoutError("DUPLICATE_ITEMS 核对重复条目，有场次请用事实组")
    if groups and items:
        raise LayoutError("AGENDA_BOUND 已自动排入冻结议程，请勿重复传 items，额外内容用 details")
    candidates = {h["path"]:h for h in heroes}
    hero = data.get("hero")
    if hero and hero not in candidates:
        raise LayoutError("UNKNOWN_HERO 仅传已准备的图库相对文件名，附件自动绑定")
    if hero and (pictures or charts or hero in codes):
        raise LayoutError("MEDIA_CONFLICT 附件或图表已占主视觉，请省略 hero")
    if not (hero or pictures or charts or data["compact"] or len(items)+len(groups)>6):
        hero = next((n for n in candidates if n not in codes),None)
    info = {n:image_info(folder,n) for n in [*required,*([hero] if hero else [])]}
    tone = next((t["id"] for t in tones if t["path"]==(hero or next(iter(pictures),None))),"")
    attrs = f' data-tone="{tone}"' if tone and not facts.get("color_locks") and re.fullmatch(r"t\d+",tone) else ""
    text = {k:escape(data.get(k,"")) for k in TEXT}
    title,tag = text["title"],text["tag"]
    fixed = (aspect=="9:16" and hero and not (required or charts or qr or data.get("person") or facts.get("color_locks"))
             and not data["compact"] and measure(data["title"])<=15 and measure(" ".join(details))<=28)
    use_fixed = fixed and ((recipe=="05" and groups and len(groups)<=6 and
                             all(len(g["keep"])==2 and measure("".join(g["keep"]))<=22 for g in groups))
                         or (recipe=="07" and not groups and 1<=len(items)<=4 and
                             all(measure(i)<=13 for i in items)))
    if lock and not use_fixed:
        raise LayoutError("LOCKED_TEMPLATE_INCOMPATIBLE 原版式无法承载全部字段，请确认换版")
    if use_fixed:
        vals = dict(TITLE=title,TAG=tag,HERO_URI=escape(hero))
        extra = escape("　".join(details))
        if recipe=="05":
            vals.update(TIMELINE_ITEMS=timeline(groups),DATE_AND_PLACE=extra)
        else:
            vals.update(ROLE_CARDS="".join(f'<div class="role-card"><div class="role-name">{escape(i)}</div></div>'
                                           for i in items), PERKS_OR_CONTACT=extra)
        markup = fill_fixed(recipe,vals).replace('class="poster-canvas"',f'class="poster-canvas" data-layout="fixed"{attrs}',1)
        size = title_size(data["title"], 780 if recipe=="07" else (560 if extra else 910), 104)
        markup = markup.replace('<div class="footer"><span>'+extra+'</span>', '<div class="footer">'+extra)
        markup += (f'<style>.inner .h1{{font-size:{size}px;line-height:1.16}}'
                   '.poster-canvas .inner{grid-template-rows:minmax(0,1fr) auto auto}'
                   '.badge:empty,.footer:empty,.footer:has(>span:empty){display:none}'
                   '.inner .footer{overflow-wrap:anywhere}.inner .hero-top img{display:block}'
                   '.inner .tl-item{padding:32px 0;font-size:42px}</style>')
        return markup, dict(route="fixed",recipe=recipe,hero=hero)
    modules = []
    person = text["person"]
    portrait = next((n for n in pictures if n not in labels),None) if person else None
    if portrait and sum(n not in labels for n in pictures)>1:
        raise LayoutError("AMBIGUOUS_PHOTO 请在事实清单中标明其余实物图签，确认人物对应关系")
    gallery = [n for n in pictures if n!=portrait]
    head = (f'<div class="eyebrow">{tag}</div>' if tag else "")+f'<h1>{title}</h1>'
    if person:
        tag_person = (f'<strong class="sp-name">{person}</strong>'
                      + (f'<div class="role">{text["role"]}</div>' if text["role"] else ""))
        if portrait:
            ratio,transparent = info[portrait]
            fraction = 44 if ratio<.86 else 60 if ratio>1.24 else 52
            mode = "clear" if transparent else "framed"
            modules.append(f'<section class="profile {mode}" style="--photo:{fraction}%">'
                           f'<img src="{escape(portrait)}"><div>{tag_person}</div></section>')
        else:
            modules.append(f'<section>{tag_person}</section>')
    if gallery:
        cols = {1:1,2:2,3:3,4:2,5:3,6:3}[len(gallery)]
        figures = []
        for n in gallery:
            link = labels.get(n)
            group = f' data-asset-group="{link["id"]}"' if link else ""
            cap = f'<figcaption>{escape(link["label"])}</figcaption>' if link else ""
            figures.append(f'<figure{group}><img src="{escape(n)}">{cap}</figure>')
        pairs = (len(gallery)==2 and not (portrait or items or groups or charts or wide)
                 and height>1080 and all(n in labels for n in gallery) and min(info[n][0] for n in gallery)>.58)
        modules.append(f'<section class="gallery{" pairs" if pairs else ""}" style="--cols:{cols}">{"".join(figures)}</section>')
    if groups:
        modules.append(f'<section class="schedule">{timeline(groups)}</section>')
    if items:
        modules.append('<section class="entries">'+"".join(f'<p>{escape(s)}</p>' for s in items)+'</section>')
    for key in charts:
        if not re.fullmatch(r"chart_\d+",key):
            raise LayoutError("UNKNOWN_CHART")
        modules.append(f'<section class="plot"><div data-chart="{key}"></div></section>')
    footer = "".join(f'<p>{escape(v)}</p>' for v in details)
    if codes or qr:
        image = '<div data-qr></div>'
        caption = text["qr_label"]
        group = ""
        if codes:
            link = labels[codes[0]]
            caption = escape(link["label"])
            image = f'<img src="{escape(codes[0])}">'
            group = f' data-asset-group="{link["id"]}"'
        seal = f'<div class="seal"{group}>{image}<span>{caption}</span></div>'
    else:
        seal = ""
    bottom = f'<footer><div>{footer}</div>{seal}</footer>' if footer or seal else ""
    dense = data["compact"] or len(items)+len(groups)+len(details)+len(pictures)>6 or height<=1080
    split = wide and bool(hero or modules)
    art = ""
    if hero:
        pos = candidates[hero].get("position",(.5,.5))
        x,y = [round(max(0,min(1,float(v)))*100) for v in pos]
        art = f'<img class="art" src="{escape(hero)}" style="object-position:{x}% {y}%">'
    limit = 76 if data["compact"] else (140 if wide else 100 if dense else 126)
    size = title_size(data["title"],width*.43 if split else width-144,limit)
    form = "wide" if split else ("statement" if not art and not modules else ("data" if charts else "stack"))
    if split:
        body = f'<div class="copy"><header>{head}</header>{"".join(modules) if art else ""}{bottom}</div>'
        body += art or '<div class="content">'+"".join(modules)+'</div>'
    else:
        body = f'<header>{head}</header>'+art+"".join(modules)+bottom
    face = "art-serif" if recipe in ("01","11") else "sans"
    gap = 24 if dense else 42
    settings = f'--w:{width}px;--h:{height}px;--sz:{size}px;--gap:{gap}px;--face:var(--font-{face});'
    locks = facts.get("color_locks",{})
    settings += "".join(f'--{key}:{value};' for key,value in locks.items())
    if locks.get("accent"):
        settings += f'--detail:{locks["accent"]};'
    markup = (f'<style>{CSS}</style><main class="poster-canvas {form}{" dense" if dense else ""}"'
              f' data-layout="modules" style="{settings}"{attrs}>{body}</main>')
    return markup, dict(route="modules",recipe=recipe,form=form,hero=hero,items=len(items),
                        groups=len(groups),photos=len(pictures),charts=len(charts),
                        photo_mode=("transparent" if info[portrait][1] else "original") if portrait else None)


CSS = """
*{box-sizing:border-box;margin:0}
.poster-canvas{width:var(--w);height:var(--h);padding:68px;display:flex;flex-direction:column;
 gap:var(--gap);background:var(--bg);color:var(--body,var(--ink));font:600 38px/1.35 var(--font-sans);
 letter-spacing:.015em;overflow-wrap:anywhere}
.poster-canvas.dense{padding:54px}
.poster-canvas h1{font:900 var(--sz)/1.16 var(--face);letter-spacing:0;text-wrap:balance;color:var(--title,var(--ink))}
.eyebrow,.role,.tl-time,figcaption,.seal span{font-weight:750;color:var(--detail,var(--accent-text))}
.eyebrow{display:flex;align-items:center;gap:22px;font-size:34px;margin-bottom:28px}
.eyebrow:before{content:"";width:75px;height:6px;background:currentColor}
.statement{justify-content:center;border-top:20px solid var(--accent)}
.poster-canvas.wide{display:grid;grid-template-columns:1fr 1.08fr;align-items:stretch}
.copy,.content{display:flex;flex-direction:column;justify-content:center;gap:var(--gap);min-width:0;min-height:0}
.poster-canvas img{display:block;object-fit:contain;min-height:0;min-width:0}
.poster-canvas .art{width:100%;height:0;flex:1 1 0;min-height:210px;object-fit:cover}
.wide .art{height:100%;min-height:0}
.profile{display:grid;grid-template-columns:var(--photo) minmax(0,1fr);align-items:center;gap:38px;min-height:260px;
 flex:1 1 0;border-block:2px solid var(--border);padding-block:20px}
.profile img{height:100%;width:100%;object-position:center}
.profile.clear img{object-position:center bottom}
.profile.clear{background:var(--surface);padding-bottom:0}
.sp-name{font-size:clamp(46px,1.7em,74px);line-height:1.2;word-break:keep-all}
.role{margin-top:18px;font-size:34px}
.gallery{display:grid;grid-template-columns:repeat(var(--cols),minmax(0,1fr));grid-auto-rows:minmax(0,1fr);
 gap:24px;flex:1 1 0;min-height:260px}
figure{display:flex;flex-direction:column;gap:16px;align-items:center;min-height:0}
figure img{width:100%;flex:1 1 0;height:0}
figcaption{font-size:34px}
.entries,.schedule{display:flex;flex-direction:column;justify-content:center}
.stack:not(:has(.art,.profile,.gallery,.plot)) :is(.entries,.schedule){flex:1}
.entries p,.tl-item{font-weight:740;display:flex;gap:32px;align-items:baseline;padding:24px 0;border-top:2px solid var(--border)}
.entries p:before{content:"";width:16px;height:16px;background:var(--accent);flex:none}
.tl-time{white-space:nowrap;font-variant-numeric:tabular-nums}
.plot{display:grid;align-items:center;min-height:200px;flex:1 1 0;grid-template-rows:minmax(0,1fr)}
.data{justify-content:center}
.data header{border-bottom:4px solid var(--accent);padding-bottom:var(--gap)}
.data .plot{flex:0 1 auto}
.data:has(>header:first-child + .plot:last-child){gap:130px}
.plot>div{width:100%;max-height:100%;display:grid;align-items:center;min-height:0}
.plot svg{width:100%;max-height:100%;display:block}
.pairs{grid-template-columns:1fr}
.pairs figure{flex-direction:row;gap:42px;border-top:2px solid var(--border);padding-top:18px}
.pairs figure:nth-child(even){flex-direction:row-reverse}
.pairs figure img{width:60%;height:100%;object-position:left center;flex:none}
.pairs figure:nth-child(even) img{object-position:right center}
.pairs figcaption{font-size:52px;flex:1}
.pairs figure:nth-child(even) figcaption{text-align:right}
footer{display:flex;align-items:center;justify-content:space-between;gap:30px;border-top:3px solid var(--ink);padding-top:30px}
footer p+p{margin-top:10px}
footer p:first-child{font-size:1.16em;font-weight:820}
.seal{display:flex;align-items:center;gap:18px;flex:none}
.seal span{max-width:160px;font-size:30px}
.seal img,.seal svg,.seal [data-qr]{display:block;width:190px;height:190px}
.dense :is(.entries p,.tl-item){padding:14px 0;font-size:36px}
.dense .eyebrow{margin-bottom:16px}
.dense footer{padding-top:20px;font-size:34px}
.wide footer{font-size:40px}
.wide .eyebrow{font-size:40px}
"""


def run(folder, revision, base):
    from render_and_inspect import render_poster, stage_revision
    folder = folder.resolve(strict=True)
    def local(name):
        file = folder/name
        if file.is_symlink() or not file.is_file() or file.stat().st_nlink!=1:
            raise LayoutError("INVALID_SESSION_FILE")
        return file
    spec = json.loads(local("brief.json").read_text(encoding="utf-8"))
    facts = read_facts(local("facts.json" if (folder/"facts.json").exists() else "facts.txt"))
    if not isinstance(spec,dict) or not isinstance(facts,dict) or not facts:
        raise LayoutError("NEED_SOURCE_FACTS")
    aspect = spec.pop("aspect",facts.get("aspect","9:16"))
    recipe,mood = spec.pop("recipe",""),spec.pop("mood","")
    color_mode = spec.pop("color_mode","hybrid")
    if color_mode not in ("locked","hybrid","photo"):
        raise LayoutError("INVALID_COLOR_MODE")
    lock = spec.pop("lock",False)
    if not re.fullmatch(r"0[1-9]|1[0-2]",mood) or type(lock) is not bool:
        raise LayoutError("INVALID_SELECTION")
    pal = get_mood_palette(mood)
    qr = spec.pop("qr","")
    if qr and not facts.get("required_qr"):
        raise LayoutError("UNBOUND_QR")
    hero = spec.get("hero")
    heroes = []
    if hero:
        if not re.fullmatch(r"sc0[1-8]_\d{2}\.(jpg|png|webp)",hero):
            raise LayoutError("UNKNOWN_HERO 使用 prepare assets 返回的图库文件名")
        heroes.append(dict(path=hero))
    charts = {}
    for kind,values in (("bar",facts.get("bar_values")),("kpi",facts.get("progress_values"))):
        if values:
            rows = []
            units = set()
            for name,value in values.items():
                match = re.fullmatch(r"([+\-]?\d+(?:\.\d+)?)(.+)",value)
                if not match:
                    raise LayoutError("INVALID_UNIT")
                units.add(match[2])
                rows.append(dict(label=name,value=match[1]))
            if len(units)!=1:
                raise LayoutError("MIXED_UNITS 请将不同单位分图")
            key = f"chart_{len(charts)+1}"
            charts[key] = render_chart_svg(kind,rows,unit=units.pop(),mood=pal["id"],uid_prefix=key,
                                           accent=facts.get("color_locks",{}).get("accent"))
    markup,plan = compose(folder,spec,facts,recipe=recipe,aspect=aspect,heroes=heroes,
                          charts=charts,qr=bool(qr),lock=lock)
    if charts:
        facts["required_charts"] = {k:chart_metadata(v)["rendered_count"] for k,v in charts.items()}
        for k,svg in charts.items():
            markup = markup.replace(f'<div data-chart="{k}"></div>', f'<div data-chart="{k}">{svg}</div>')
    if qr:
        markup = markup.replace('<div data-qr></div>',f'<div data-qr>{generate_qr_svg(qr)}</div>')
    if facts.get("allow_long"):
        raise LayoutError("FIXED_ASPECT_ONLY 使用可变高度通道")
    css = pal["css_vars"]
    source = hero or next((n for n in facts.get("required_assets",[])
                          if facts.get("asset_labels",{}).get(n,{}).get("kind")!="qr"),None)
    if source and color_mode!="locked" and not facts.get("color_locks"):
        art = sample_art(folder/source,pal["dark"],root=folder)
        css = format_palette_css_vars(resolve_palette(pal,art["palette"],color_mode))
    plan["color_mode"] = "locked" if facts.get("color_locks") or not source else color_mode
    markup = '<meta charset="utf-8"><style>*{box-sizing:border-box;margin:0}'+get_local_font_css()+css+"</style>"+markup
    marker = folder/"delivery.json"
    previous = json.loads(local("delivery.json").read_text()) if marker.exists() else {}
    if base!=previous.get("revision",0) or revision<=base or base<0:
        raise LayoutError("STALE_REVISION")
    draft = folder/f"draft_v{revision}.html"
    png = folder/f"candidate_{revision}.png"
    if any(f.exists() or f.is_symlink() for f in (draft,png,png.with_name(png.stem+"_share.jpg"))):
        raise LayoutError("FRESH_REVISION_REQUIRED")
    with draft.open("x",encoding="utf-8") as stream:
        stream.write(markup)
    report = render_poster(draft,png,scale=2,export_jpg=True,aspect=aspect,facts=facts,asset_root=folder)
    report["layout"] = plan
    if report["pass"]:
        report["record"] = stage_revision(folder,draft,png,report,revision,base,previous)
    return report


if __name__=="__main__":
    parser=argparse.ArgumentParser(description="Stage a checked poster from session brief.json + facts.json")
    parser.add_argument("session",type=Path)
    parser.add_argument("--stage",nargs=2,type=int,required=True,metavar=("REV","BASE"))
    args=parser.parse_args()
    try:
        result=run(args.session,*args.stage)
    except (OSError,ValueError,TypeError,KeyError,AttributeError) as exc:
        result={"pass":False,"reason":str(exc) if isinstance(exc,LayoutError) else "INVALID_INPUT_OR_RESOURCE"}
    print(json.dumps(result,ensure_ascii=False))
    sys.exit(0 if result["pass"] else 2)
