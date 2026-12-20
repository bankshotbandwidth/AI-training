"""Template selection and the public art brief. No cloud calls or imported browser here."""
import json
import re
from pathlib import Path
from canvas_facts import ASPECT_PRESETS,compact

ROOT = Path(__file__).resolve().parents[1]
DESIGNS = {p.parent.name: json.loads(p.read_text(encoding="utf-8"))
           for p in sorted((ROOT/"assets/editions").glob("*/design.json"))}
LIBRARY = {a["id"]: a for a in json.loads((ROOT/"assets/curated_heroes/manifest.json").read_text())["heroes"]}
NIGHT = "夜场运动摄影，低角度特写，深黑色夜空，球场边的靛蓝和紫色霓虹逆光，清晰照亮人物面部与橙色篮球，速度感，真实解剖，电影海报质感"
SERIES = {
    'full_bleed_overlay':'整版出血大片压字', 'editorial_magazine':'杂志编辑风',
    'vertical_oriental':'新中式竖排诗意', 'mega_number':'巨型数字冲击',
    'diagonal_kinetic':'斜切动感赛事', 'ceremonial_center':'居中仪式感画框'
}
BASKETBALL = ('day','night','three')
def ranked(b):
    text = compact(b.get('title','')+' '+b.get('tag','')).lower()
    types=set(b).intersection(('speakers','jobs','prizes'))
    if len(types)>1:raise ValueError('SEPARATE_ITEM_LISTS')
    if 'speakers' in types:return ['faculty']
    if 'prizes' in types:return ['rewards']
    for key in ('internal','social','gradjobs','faculty','rewards'):
        if key==text or any(word in text for word in DESIGNS[key]['keywords']):
            return [key]
    if 'jobs' not in types and any(k in text for k in ('讲师','主讲人','双人分享')):return ['faculty']
    if 'jobs' in types:
        if any(w in text for w in ('校园招聘','校招','秋招','春招','实习生')):return ['gradjobs']
        raise ValueError('CHOOSE_RECRUITMENT_TYPE')
    if text in DESIGNS:
        return [text]
    if any(word in text for word in ('篮球','女篮','3v3','三人制篮球')):
        first = 'night' if any(w in text for w in ('女篮','夜场','摄影')) else (
            'three' if any(w in text for w in ('数字版','巨型数字','3v3篮球','三人制篮球','三人篮球')) else 'day')
        return [first]+[key for key in BASKETBALL if key!=first]
    matches=[]
    for key,d in DESIGNS.items():
        weight=max((len(w) for w in d['keywords'] if compact(w).lower() in text),default=0)
        if d.get('scene')==text or d['name']==text: weight+=100
        if d.get('series')=='vertical_oriental' and key in ('lotus','snow','magnolia','leaves'):
            if any(kw in text for kw in d['keywords'] if len(kw)==2 and kw!='节气'):weight+=10
        if weight:matches.append((weight, int('series' in d),key))
    if not matches:raise ValueError('CHOOSE_TEMPLATE')
    # Prefer the selected classic edition over a similarly named earlier trial.
    if any(v[1] for v in matches):matches=[v for v in matches if v[1]]
    matches.sort(reverse=True)
    if len(matches)>1 and matches[0][:2]==matches[1][:2]:raise ValueError('CHOOSE_TEMPLATE')
    return [v[2] for v in matches]
def pick(b):
    choice=b.get("template","auto")
    if choice=="auto":choice=ranked(b)[0]
    if not isinstance(choice,str) or choice not in DESIGNS:raise ValueError("UNKNOWN_TEMPLATE")
    d=DESIGNS[choice]
    if choice!='internal':
        if "edition" in b:raise ValueError("INTERNAL_EDITION_ONLY")
        return d
    edition=b.get("edition","press")
    if not isinstance(edition,str) or edition not in d["editions"]:raise ValueError("UNKNOWN_EDITION")
    selected=dict(d,**d["editions"][edition],edition=edition)
    # Supplied or generated covers have no implied permission to add stock photography.
    if 'inset' in selected:
        from classic import width_of
        if (b.get('cover_image') or b.get('mode')=='dynamic' or
                b.get('aspect','3:4') not in ('3:4','9:16') or width_of(b.get('title',''))>10):
            selected.pop('inset')
    return selected

def catalog(query=None,series=None):
    def visible(d):
        return not series or (series=="办公场景" and d.get("kind")=="office") or d.get('series')==series or SERIES.get(d.get('series'))==series
    if query:
        choices=[describe(DESIGNS[k]) for k in ranked({'title':query}) if visible(DESIGNS[k])]
        if not choices:raise ValueError("CHOOSE_TEMPLATE")
        return dict(choices[0],alternatives=choices[1:])
    return [describe(d) for d in sorted(DESIGNS.values(),key=lambda d:d.get('order',999)) if visible(d)]

def hero_file(d):
    key=d["art"]
    if key in LIBRARY:
        return ROOT/"assets/curated_heroes"/LIBRARY[key]["file"]
    return ROOT/"assets/plates"/key

def draw_aspect(b):
    aspect=b.get("aspect","3:4")
    if aspect not in ASPECT_PRESETS: raise ValueError("INVALID_ASPECT")
    d=pick(b)
    key=d["id"]
    if key=="internal":
        if d["edition"] in ("sun","blue"):return "3:4"
        if d["edition"] in ("steel","bridge","team") and aspect in ("16:9","2.35:1"):return "1:1"
    if d.get("kind")=="office":return "16:9"
    if d.get("series"):
        wide=aspect in ("16:9","2.35:1")
        if d["series"]=="full_bleed_overlay":
            return "1:1" if wide else aspect
        if d["series"]=="vertical_oriental":return "16:9" if wide else aspect
        if key=='three' and aspect=='1:1':return '3:4'
        if aspect in ("9:16","16:9"):return "1:1"
        return "16:9" if aspect=="1:1" else "1:1"
    if aspect in ("16:9","2.35:1"):
        return "1:1" if key in ("forum","safe","paper","read") else "16:9"
    if key in ("ride","hire","tea","launch"): return "16:9"
    if key in ("safe","forum","paper"): return "1:1"
    if key in ("court","dragon","gala","fair","read"):
        return "1:1" if aspect=="1:1" else "3:4"
    return aspect

def wan_prompt(brief,subject):
    if brief.get("mode")!="dynamic": raise ValueError("DYNAMIC_ONLY")
    d=pick(brief)
    if brief.get("hero"): raise ValueError("ALREADY_BOUND")
    if brief.get("palette","original")!="original" and not (d["id"]=="court" and brief["palette"]=="night"):
        raise ValueError("INVALID_PALETTE")
    style=NIGHT if brief.get("palette")=="night" else d["style"]
    space=d["space"]
    wide=brief.get("aspect") in ("16:9","2.35:1")
    if d.get('series'):
        if wide and d["series"]=="vertical_oriental":
            space="横构图，主体在中间偏左，右侧、下沿保留安静同色区域"
        elif wide and d["series"]=="full_bleed_overlay":
            space="方形照片放在横版右侧，主体在画面中间，四边各留出至少两成，左边缘自然过渡"
        elif d["series"] in ("diagonal_kinetic","editorial_magazine","mega_number","ceremonial_center"):
            space+="。主体、头部和关键道具在中间一半区域，不要接近边缘"
    if wide and d["id"] in ("court","dragon","gala","fair"):
        space="横构图，主体完整，集中右侧约三分之一处，左侧保持安静并自然延展。"+("左侧大面积纯黑" if d["id"]=="court" else "")
    if brief.get('aspect')=='1:1' and d['id']=='court':
        space="主体在右侧，面部在右上区域，不裁切篮球，左半边近黑，下沿自然渐暗"
    return f"{subject}。{style}。{space}。纯画面，服装无印字，无标题、字符、数字、队标、品牌、水印、签名、二维码或边框。"

def describe(d):
    return dict(**({"editions":d["editions"]} if "editions" in d else {}),
                template=d["id"],name=d["name"],keywords=d["keywords"],
                series="办公场景" if d.get("kind")=="office" else SERIES.get(d.get("series"),"早期款"),requires_number=d.get("series")=="mega_number",
                preview="assets/editions/"+d["id"]+"/preview.jpg",art=d["art"],
                sample="assets/editions/"+d["id"]+"/design.json")
